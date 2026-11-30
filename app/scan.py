"""Inventory lookup and print views for authorized library staff."""

import re

from flask import Blueprint, Response, render_template, request

from .accounts import api, token
from .api_client import APIError
from .routes import inventory_return_to, require_manager

bp = Blueprint("scan", __name__, url_prefix="/inventaire")
COPY_PREFIX = "CINEVAULT:COPY:"
UUID_TEXT = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
COPY_CODE = re.compile(rf"(?:CINEVAULT:COPY:)?{UUID_TEXT}", re.ASCII | re.IGNORECASE)
EAN_CODE = re.compile(r"[0-9]{13}", re.ASCII)


@bp.after_request
def prevent_cache(response):
    response.headers["Cache-Control"] = "no-store"
    if request.endpoint in ("scan.identify", "scan.inspect_copy"):
        response.headers["Permissions-Policy"] = "camera=(self), microphone=()"
    return response


def scan_page(**values):
    return render_template(
        "inventory_scan.html", return_inventory=inventory_return_to(request.args.get("return_to")),
        **values,
    )


@bp.route("/identifier", methods=["GET", "POST"])
def identify():
    require_manager()
    if request.method == "GET":
        return scan_page()
    code = request.form.get("code", "").strip()
    after = request.form.get("after")
    if (
        len(request.form.getlist("code")) != 1
        or len(request.form.getlist("after")) > 1
        or not (COPY_CODE.fullmatch(code) or EAN_CODE.fullmatch(code))
        or (
            after is not None
            and (not re.fullmatch(UUID_TEXT, after) or not EAN_CODE.fullmatch(code))
        )
    ):
        return scan_page(
            message="Saisissez un identifiant de copie ou un EAN-13 valide."
        ), 422
    try:
        result = api().inventory_lookup(token(), code, after=after)
    except APIError as exc:
        if exc.status not in (404, 422):
            raise
        message = (
            "Cet exemplaire est introuvable."
            if exc.status == 404
            else "Vérifiez l’identifiant ou le chiffre de contrôle de l’EAN."
        )
        return scan_page(code=code, message=message), exc.status
    return scan_page(code=code, result=result)


def copy_result(copy_id):
    identity = str(copy_id)
    result = api().inventory_lookup(token(), identity)
    if result["kind"] != "copy" or result["copy"]["id"] != identity:
        raise APIError(503, "Réponse invalide du service de données.")
    return result


@bp.get("/exemplaires/<uuid:copy_id>/identifier")
def inspect_copy(copy_id):
    require_manager()
    result = copy_result(copy_id)
    return scan_page(result=result, code=str(copy_id))


@bp.get("/exemplaires/<uuid:copy_id>/etiquette")
def label(copy_id):
    require_manager()
    result = copy_result(copy_id)
    return render_template(
        "inventory_label.html",
        result=result,
        caption=COPY_PREFIX + str(copy_id).upper(),
    )


@bp.get("/exemplaires/<uuid:copy_id>/etiquette/qr")
def qr(copy_id):
    require_manager()
    copy_result(copy_id)
    from qrcodegen import QrCode

    matrix = QrCode.encode_text(COPY_PREFIX + str(copy_id).upper(), QrCode.Ecc.MEDIUM)
    side = matrix.get_size()
    margin = 4
    squares = "".join(
        f"M{x + margin},{y + margin}h1v1h-1z"
        for y in range(side)
        for x in range(side)
        if matrix.get_module(x, y)
    )
    size = side + 2 * margin
    return Response(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'shape-rendering="crispEdges"><rect width="{size}" height="{size}" fill="#fff"/>'
        f'<path fill="#000" d="{squares}"/></svg>',
        mimetype="image/svg+xml",
    )
