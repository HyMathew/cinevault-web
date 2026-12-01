"""Offline provenance and integrity receipt for CineVault demo media."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

FILM_ID_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,63}\Z")
ASSET_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\.webp\Z")
MEDIA_TYPES = ("poster", "backdrop")
AMBIGUOUS = frozenset(
    "?|a verifier|à vérifier|aucune|inconnu|inconnue|n/a|none|pending|tbd|to verify|todo|unknown".split(
        "|"
    )
)
NOTICE = (
    "Offline integrity and declared provenance receipt only; "
    "does not assess legal redistribution rights."
)


def _clean_https(value):
    if not isinstance(value, str) or not value:
        return None
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            return None
        port = parsed.port
    except ValueError:
        return None
    host = f"[{parsed.hostname.lower()}]" if ":" in parsed.hostname else parsed.hostname.lower()
    return f"https://{host}{f':{port}' if port not in (None, 443) else ''}{parsed.path or '/'}"


def _verify_variant(root, variant):
    if not isinstance(variant, dict):
        return None, "invalid_variant"
    name = variant.get("path")
    if not isinstance(name, str) or not name:
        return None, "file_missing"
    if any(tok in name for tok in ("/", "\\", "..", ":")) or Path(name).is_absolute():
        return None, "file_outside_root"
    if ASSET_RE.fullmatch(name) is None:
        return None, "invalid_asset_name"
    candidate = root / name
    try:
        if candidate.is_symlink():
            return None, "file_outside_root"
        if not candidate.is_file():
            return {"file": name, "sha256": None}, "file_missing"
        resolved = candidate.resolve(strict=True)
        if not resolved.is_relative_to(root) or resolved != candidate:
            return None, "file_outside_root"
        with candidate.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
    except OSError:
        return {"file": name, "sha256": None}, "file_unreadable"
    declared = variant.get("sha256")
    err = "digest_mismatch" if declared is not None and declared != actual else None
    return {"file": name, "sha256": actual}, err


def _check_media(root, film_id, media_type, media):
    review, errors, files = [], [], []
    source, declared_license, license_url = "", "", ""
    if not isinstance(media, dict):
        errors.append("invalid_media")
    else:
        credit = media.get("attribution")
        if not isinstance(credit, dict):
            review.extend(["missing_source", "missing_license"])
        else:
            raw_source = credit.get("sourceUrl")
            source = _clean_https(raw_source) or "" if raw_source else ""
            if not source:
                review.append("missing_source" if not raw_source else "invalid_source")
            raw_license = credit.get("license")
            if raw_license is None or (isinstance(raw_license, str) and not raw_license.strip()):
                review.append("missing_license")
            elif not isinstance(raw_license, str) or any(
                ord(c) < 32 or ord(c) == 127 for c in raw_license
            ):
                review.append("ambiguous_license")
            else:
                declared_license = " ".join(raw_license.strip().split())
                if declared_license.lower() in AMBIGUOUS or "?" in declared_license:
                    review.append("ambiguous_license")
            raw_lurl = credit.get("licenseUrl") or ""
            if raw_lurl:
                license_url = _clean_https(raw_lurl) or ""
                if not license_url:
                    review.append("invalid_license_url")
            elif declared_license and declared_license != "Public domain":
                review.append("missing_license_url")
        variants = media.get("variants")
        if not isinstance(variants, list) or not variants:
            errors.append("missing_variants")
        else:
            for variant in variants:
                record, err = _verify_variant(root, variant)
                if record is not None:
                    files.append(record)
                if err is not None:
                    errors.append(err)
    item = {
        "film_id": film_id,
        "media_type": media_type,
        "status": "refused" if errors else ("review" if review else "ok"),
        "source": source,
        "license": declared_license,
        "license_url": license_url,
        "files": files,
    }
    return item | ({"review": review} if review else {}) | ({"errors": errors} if errors else {})


def verify_demo_media_provenance(manifest_path, asset_root=None):
    """Inspect a CineVault demo media manifest and return a JSON receipt and exit code."""
    errors, items = [], []
    by_media_type = {kind: {"ok": 0, "review": 0, "refused": 0} for kind in MEDIA_TYPES}
    manifest_sha256, manifest = "", None
    try:
        raw = Path(manifest_path).read_bytes()
        manifest_sha256 = hashlib.sha256(raw).hexdigest()
        manifest = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        manifest = None
    if not isinstance(manifest, dict):
        errors.append("invalid_manifest")
    else:
        raw_root = asset_root if asset_root is not None else manifest.get("asset_root")
        try:
            path = Path(raw_root) if isinstance(raw_root, (str, Path)) and raw_root else None
            root = path.resolve(strict=True) if path is not None and path.is_dir() else None
        except OSError:
            root = None
        if root is None:
            errors.append("invalid_asset_root")
        films = manifest.get("films")
        ver = manifest.get("version")
        if type(ver) is not int or ver != 1 or not isinstance(films, dict) or not films:
            errors.append("invalid_manifest")
        elif root is not None:
            for film_id in sorted(films, key=str):
                film = films[film_id]
                if not isinstance(film_id, str) or FILM_ID_RE.fullmatch(film_id) is None:
                    errors.append("invalid_film_id")
                elif not isinstance(film, dict):
                    errors.append("invalid_film")
                else:
                    for kind in MEDIA_TYPES:
                        if film.get(kind) is not None:
                            item = _check_media(root, film_id, kind, film[kind])
                            items.append(item)
                            by_media_type[kind][item["status"]] += 1
            if not items:
                errors.append("no_declared_media")
    refused = bool(errors) or any(item["status"] == "refused" for item in items)
    review = any(item["status"] == "review" for item in items)
    status, code = ("refused", 1) if refused else (("review", 2) if review else ("ok", 0))
    report = {
        "status": status,
        "notice": NOTICE,
        "manifest_sha256": manifest_sha256,
        "by_media_type": by_media_type,
        "items": items,
    } | ({"errors": errors} if errors else {})
    return report, code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path, help="Demo media manifest JSON.")
    parser.add_argument("--asset-root", type=Path, default=None, help="Optional local WebP root.")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output path.")
    args = parser.parse_args(argv)
    report, code = verify_demo_media_provenance(args.manifest, args.asset_root)
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if code == 1:
        sys.stderr.write(rendered)
    elif args.output is not None:
        try:
            with args.output.open("x", encoding="utf-8") as output:
                output.write(rendered)
        except OSError:
            parser.error("Choose a new, writable JSON receipt path.")
        sys.stdout.write(f"status={report['status']} items={len(report['items'])}\n")
    else:
        sys.stdout.write(rendered)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
