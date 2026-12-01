"""Optional, local artwork for a disposable demonstration catalogue."""

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from flask import abort, send_file

_FILM_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,63}\Z")
_ASSET = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\.webp\Z")
_MEDIA_TYPES = ("poster", "backdrop")


def _https(value):
    if not isinstance(value, str) or any(char.isspace() or ord(char) < 32 for char in value):
        raise ValueError("Invalid media credit")
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError("Invalid media credit")


def _verified_asset(root, asset):
    name = asset["path"]
    if _ASSET.fullmatch(name) is None:
        raise ValueError("Invalid artwork name")
    if any(type(asset[key]) is not int or asset[key] < 1 for key in ("width", "height", "bytes")):
        raise ValueError("Invalid artwork dimensions")
    path = root / name
    if path.resolve() != path or path.stat().st_size != asset["bytes"]:
        raise ValueError("Invalid artwork file")
    with path.open("rb") as handle:
        header = handle.read(12)
        if header[:4] != b"RIFF" or header[8:] != b"WEBP":
            raise ValueError("Invalid artwork format")
        handle.seek(0)
        if hashlib.file_digest(handle, "sha256").hexdigest() != asset["sha256"]:
            raise ValueError("Invalid artwork digest")
    return name, path


def install_demo_media(app, manifest_path):
    """Load validated public assets once and register only the declared filenames."""
    try:
        path = Path(manifest_path)
        if not path.is_absolute():
            raise ValueError("The manifest path must be absolute")
        manifest = json.loads(path.read_bytes())
        root = Path(manifest["asset_root"])
        films = manifest["films"]
        featured_id = manifest["featured_id"]
        if (
            manifest["version"] != 1
            or not root.is_absolute()
            or not root.is_dir()
            or not isinstance(films, dict)
            or featured_id not in films
        ):
            raise ValueError("Invalid demonstration manifest")
        root = root.resolve(strict=True)
        assets = {}
        for film_id, film in films.items():
            if not _FILM_ID.fullmatch(film_id):
                raise ValueError("Invalid film id")
            if (
                not isinstance(film["title"], str)
                or not isinstance(film["director"], str)
                or type(film["year"]) is not int
            ):
                raise ValueError("Missing film identity")
            for kind in _MEDIA_TYPES:
                media = film.get(kind)
                if media is None:
                    continue
                credit = media["attribution"]
                _https(credit["sourceUrl"])
                if credit["licenseUrl"] or credit["license"] != "Public domain":
                    _https(credit["licenseUrl"])
                variants = media["variants"]
                if not isinstance(variants, list) or not variants:
                    raise ValueError("Missing artwork variants")
                widths = [item["width"] for item in variants]
                if widths != sorted(set(widths)):
                    raise ValueError("Artwork widths must be unique and sorted")
                assets.update(_verified_asset(root, variant) for variant in variants)
        if not films[featured_id].get("backdrop"):
            raise ValueError("The featured film has no still")
    except (AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        raise RuntimeError("Manifeste des médias de démonstration invalide.") from exc

    def media_for(film):
        artwork = films.get(film.get("id"))
        identity = (
            film.get("titre", film.get("title")),
            film.get("realisateur", film.get("director")),
            film.get("annee", film.get("year")),
        )
        if artwork and identity == (artwork["title"], artwork["director"], artwork["year"]):
            return artwork
        return None

    app.extensions["cinevault_demo_media"] = {
        "for_film": media_for,
        "featured_id": featured_id,
        "featured_title": films[featured_id]["title"],
    }
    app.add_template_global(media_for, name="demo_media_for")

    @app.get("/demo-media/<filename>", endpoint="demo_asset")
    def demo_asset(filename):
        asset_path = assets.get(filename)
        if asset_path is None or asset_path.resolve() != asset_path or not asset_path.is_file():
            abort(404)
        return send_file(asset_path, mimetype="image/webp", conditional=True, max_age=3600)
