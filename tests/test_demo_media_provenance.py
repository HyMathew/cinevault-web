"""Targeted offline synthetic tests for demo media provenance receipts."""

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import check_demo_media_provenance as provenance


def _webp_bytes(tag=b"SYNTH"):
    return b"RIFF" + len(tag).to_bytes(4, "little") + b"WEBP" + tag


def _build_fixture(root_dir):
    media_root = root_dir / "media-store"
    media_root.mkdir()
    poster_sm = _webp_bytes(b"POSTER-320")
    poster_lg = _webp_bytes(b"POSTER-640")
    backdrop_data = _webp_bytes(b"BACKDROP-640")
    (media_root / "fixture-poster-320.webp").write_bytes(poster_sm)
    (media_root / "fixture-poster-640.webp").write_bytes(poster_lg)
    (media_root / "fixture-still-640.webp").write_bytes(backdrop_data)

    manifest = {
        "version": 1,
        "asset_root": str(media_root),
        "featured_id": "fixture-film",
        "films": {
            "fixture-film": {
                "poster": {
                    "variants": [
                        {
                            "path": "fixture-poster-320.webp",
                            "sha256": hashlib.sha256(poster_sm).hexdigest(),
                        },
                        {"path": "fixture-poster-640.webp"},
                    ],
                    "attribution": {
                        "sourceUrl": "https://example.test/archive/poster?token=secret#top",
                        "license": "Public domain",
                        "licenseUrl": "",
                    },
                },
                "backdrop": {
                    "variants": [
                        {
                            "path": "fixture-still-640.webp",
                            "sha256": hashlib.sha256(backdrop_data).hexdigest(),
                        }
                    ],
                    "attribution": {
                        "sourceUrl": "https://example.test/archive/still?utm=campaign#frame",
                        "license": "CC BY-SA 4.0",
                        "licenseUrl": (
                            "https://creativecommons.org/licenses/by-sa/4.0/?lang=fr#deed"
                        ),
                    },
                },
            }
        },
    }
    manifest_path = root_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path, media_root, manifest, hashlib.sha256(poster_lg).hexdigest()


class TestDemoMediaProvenance(unittest.TestCase):
    def test_complete_manifest_produces_sanitized_json_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root_dir = Path(tmp)
            manifest_path, media_root, manifest, poster_lg_sha = _build_fixture(root_dir)

            report, code = provenance.verify_demo_media_provenance(manifest_path, media_root)
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "ok")
            self.assertEqual(
                report["by_media_type"],
                {
                    "poster": {"ok": 1, "review": 0, "refused": 0},
                    "backdrop": {"ok": 1, "review": 0, "refused": 0},
                },
            )
            self.assertEqual(len(report["items"]), 2)
            by_type = {item["media_type"]: item for item in report["items"]}

            poster = by_type["poster"]
            self.assertEqual(poster["status"], "ok")
            self.assertEqual(poster["source"], "https://example.test/archive/poster")
            self.assertEqual(poster["license"], "Public domain")
            self.assertEqual(
                poster["files"],
                [
                    {
                        "file": "fixture-poster-320.webp",
                        "sha256": manifest["films"]["fixture-film"]["poster"]["variants"][0][
                            "sha256"
                        ],
                    },
                    {"file": "fixture-poster-640.webp", "sha256": poster_lg_sha},
                ],
            )

            backdrop = by_type["backdrop"]
            self.assertEqual(backdrop["source"], "https://example.test/archive/still")
            self.assertEqual(backdrop["license"], "CC BY-SA 4.0")
            self.assertEqual(
                backdrop["license_url"], "https://creativecommons.org/licenses/by-sa/4.0/"
            )

            rendered = json.dumps(report, ensure_ascii=False, sort_keys=True)
            for forbidden in (
                str(root_dir),
                str(media_root),
                "token=secret",
                "utm=campaign",
                "lang=fr",
                "#top",
                "#deed",
            ):
                self.assertNotIn(forbidden, rendered)

    def test_missing_or_ambiguous_entries_require_review(self):
        cases = [
            ({"license": "", "licenseUrl": ""}, {"missing_license"}),
            ({"license": None, "licenseUrl": ""}, {"missing_license"}),
            (
                {"license": "À vérifier", "licenseUrl": "https://example.test/lic"},
                {"ambiguous_license"},
            ),
            ({"license": "CC BY 4.0", "licenseUrl": ""}, {"missing_license_url"}),
            (
                {"sourceUrl": "https://alice:secret@example.test/p?k=1"},
                {"invalid_source"},
            ),
        ]
        for updates, expected in cases:
            with self.subTest(updates=updates):
                with tempfile.TemporaryDirectory() as tmp:
                    root_dir = Path(tmp)
                    manifest_path, media_root, manifest, _ = _build_fixture(root_dir)
                    credit = manifest["films"]["fixture-film"]["poster"]["attribution"]
                    for key, value in updates.items():
                        if value is None:
                            credit.pop(key, None)
                        else:
                            credit[key] = value
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

                    report, code = provenance.verify_demo_media_provenance(
                        manifest_path, media_root
                    )
                    self.assertEqual(code, 2)
                    self.assertEqual(report["status"], "review")
                    self.assertEqual(report["by_media_type"]["poster"]["review"], 1)
                    self.assertEqual(report["by_media_type"]["backdrop"]["ok"], 1)
                    by_type = {item["media_type"]: item for item in report["items"]}
                    self.assertEqual(by_type["poster"]["status"], "review")
                    self.assertEqual(set(by_type["poster"]["review"]), expected)
                    rendered = json.dumps(report, ensure_ascii=False)
                    self.assertNotIn("secret", rendered)
                    self.assertNotIn("alice", rendered)

    def test_digest_mismatch_and_missing_file_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root_dir = Path(tmp)
            manifest_path, media_root, _, _ = _build_fixture(root_dir)

            # Wrong digest relative to manifest declaration
            tampered = _webp_bytes(b"TAMPER-320")
            (media_root / "fixture-poster-320.webp").write_bytes(tampered)
            report, code = provenance.verify_demo_media_provenance(manifest_path, media_root)
            self.assertEqual(code, 1)
            self.assertEqual(report["status"], "refused")
            by_type = {item["media_type"]: item for item in report["items"]}
            self.assertEqual(by_type["poster"]["status"], "refused")
            self.assertIn("digest_mismatch", by_type["poster"]["errors"])
            self.assertEqual(
                by_type["poster"]["files"][0]["sha256"],
                hashlib.sha256(tampered).hexdigest(),
            )
            self.assertEqual(by_type["backdrop"]["status"], "ok")

            # Missing file
            (media_root / "fixture-poster-320.webp").unlink()
            report, code = provenance.verify_demo_media_provenance(manifest_path, media_root)
            self.assertEqual(code, 1)
            by_type = {item["media_type"]: item for item in report["items"]}
            self.assertIn("file_missing", by_type["poster"]["errors"])

    def test_file_outside_root_and_symlink_are_refused(self):
        bad_paths = [
            "../escape-320.webp",
            "/etc/escape-320.webp",
            "C:\\Private\\escape-320.webp",
            "nested/fixture-poster-320.webp",
        ]
        for bad_path in bad_paths:
            with self.subTest(bad_path=bad_path):
                with tempfile.TemporaryDirectory() as tmp:
                    root_dir = Path(tmp)
                    manifest_path, media_root, manifest, _ = _build_fixture(root_dir)
                    manifest["films"]["fixture-film"]["poster"]["variants"][0]["path"] = bad_path
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

                    report, code = provenance.verify_demo_media_provenance(
                        manifest_path, media_root
                    )
                    self.assertEqual(code, 1)
                    self.assertEqual(report["status"], "refused")
                    by_type = {item["media_type"]: item for item in report["items"]}
                    self.assertIn("file_outside_root", by_type["poster"]["errors"])
                    serialized = json.dumps(report, ensure_ascii=False)
                    self.assertNotIn("Private", serialized)
                    self.assertNotIn("/etc/", serialized)
                    self.assertNotIn(str(root_dir), serialized)

        with tempfile.TemporaryDirectory() as tmp:
            root_dir = Path(tmp)
            manifest_path, media_root, _, _ = _build_fixture(root_dir)
            real_is_symlink = Path.is_symlink

            def fake_is_symlink(path_obj):
                return path_obj.name == "fixture-poster-320.webp" or real_is_symlink(path_obj)

            with patch.object(Path, "is_symlink", fake_is_symlink):
                report, code = provenance.verify_demo_media_provenance(manifest_path, media_root)
            self.assertEqual(code, 1)
            by_type = {item["media_type"]: item for item in report["items"]}
            self.assertIn("file_outside_root", by_type["poster"]["errors"])

    def test_cli_json_receipt_output_and_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root_dir = Path(tmp)
            manifest_path, media_root, manifest, _ = _build_fixture(root_dir)

            # Uses manifest asset_root when --asset-root is omitted
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = provenance.main(["--manifest", str(manifest_path)])
            self.assertEqual(code, 0)
            self.assertEqual(err_buf.getvalue(), "")
            self.assertEqual(json.loads(out_buf.getvalue())["status"], "ok")

            # Writes --output on review (exit 2)
            out_file = root_dir / "receipt.json"
            manifest["films"]["fixture-film"]["poster"]["attribution"]["license"] = "TBD"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = provenance.main(
                    ["--manifest", str(manifest_path), "--output", str(out_file)]
                )
            self.assertEqual(code, 2)
            self.assertTrue(out_file.is_file())
            self.assertEqual(json.loads(out_file.read_text(encoding="utf-8"))["status"], "review")

            # Refusal (exit 1) writes JSON to stderr and does not create --output
            refused_file = root_dir / "refused.json"
            (media_root / "fixture-poster-320.webp").unlink()
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = provenance.main(
                    ["--manifest", str(manifest_path), "--output", str(refused_file)]
                )
            self.assertEqual(code, 1)
            self.assertFalse(refused_file.exists())
            self.assertEqual(out_buf.getvalue(), "")
            self.assertEqual(json.loads(err_buf.getvalue())["status"], "refused")


if __name__ == "__main__":
    unittest.main()
