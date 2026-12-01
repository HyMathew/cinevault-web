"""Private collection screens; ownership is always checked by the API."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from .accounts import signed_in, token
from .api_client import APIError

bp = Blueprint("personal", __name__)
KINDS = {
    "owned": "Films possédés",
    "favorite": "Favoris",
    "watched": "Films vus",
    "watchlist": "Films à voir",
    "custom": "Listes personnelles",
}


def api():
    return current_app.extensions["cinevault_api"]


@bp.app_context_processor
def labels():
    return {"collection_kinds": KINDS}


@bp.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def collection_posters(movies):
    identities = [identity for identity, movie in movies.items() if movie.get("external_source")]
    return api().posters(identities) if identities else {}


@bp.route("/ma-collection/listes", methods=["GET", "POST"])
@signed_in
def collection_shelves():
    parameters = dict(request.args.items())
    if parameters.keys() - {"limit", "offset"} or len(list(request.args.items(multi=True))) != len(
        parameters
    ):
        abort(422)
    name, message, status = "", None, 200
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        try:
            api().declare_collection_shelf(token(), name)
        except APIError as exc:
            if exc.status not in (409, 422):
                raise
            status = exc.status
            message = {
                409: "Vous avez atteint la limite de 50 listes déclarées.",
                422: "Saisissez un nom de 1 à 80 caractères.",
            }[status]
        else:
            flash("Votre liste est prête.")
            return redirect(url_for("personal.collection_shelves"), code=303)
    result = api().collection_shelves(token(), **parameters)
    return render_template(
        "personal_shelves.html",
        result=result,
        posters=collection_posters(result["movies"]),
        name=name,
        message=message,
    ), status


@bp.get("/ma-collection")
@signed_in
def collection_list():
    query = request.args.to_dict()
    view = query.pop("view", "shelf")
    if view not in ("shelf", "list") or len(request.args.getlist("view")) > 1:
        abort(422)
    kind = query.get("kind", "")
    show_list_name = kind in ("", "custom")
    if not show_list_name and kind in KINDS:
        query.pop("list_name", None)
    result = api().collections(token(), **query)
    return render_template(
        "personal_collection.html",
        result=result,
        posters=collection_posters(result["movies"]),
        query=query,
        show_list_name=show_list_name,
        view=view,
    )


def _collection_redirect_params(saved):
    if not isinstance(saved, dict):
        return {}
    if saved.get("kind") != "custom":
        return {}
    list_name = saved.get("list_name")
    if not isinstance(list_name, str) or not list_name.strip():
        return {}
    return {"kind": "custom", "list_name": list_name}


@bp.route("/ma-collection/ajouter", methods=["GET", "POST"])
@bp.route("/ma-collection/<entry_id>/modifier", methods=["GET", "POST"])
@signed_in
def entry_form(entry_id=None):
    entry = api().collection_entry(token(), entry_id) if entry_id else None
    movie_id = entry["movie_id"] if entry else request.values.get("film_id", "")
    film = api().get(movie_id)
    if film is None:
        abort(404)
    values = dict(entry) if entry else {"kind": "favorite", "list_name": "", "supports": []}
    message = None
    if request.method == "POST":
        values = {
            "kind": entry["kind"] if entry else request.form.get("kind", ""),
            "list_name": request.form.get("list_name", ""),
            "supports": request.form.getlist("supports"),
            "version": request.form.get("version", ""),
        }
        body = {k: values[k] for k in ("list_name", "supports")}
        try:
            if entry:
                saved = api().update_entry(token(), entry_id, body, values["version"])
            else:
                saved = api().create_entry(
                    token(), {"movie_id": movie_id, "kind": values["kind"], **body}
                )
        except APIError as exc:
            if exc.status not in (409, 412, 422, 428):
                raise
            message = {
                409: "Ce film figure déjà dans cette partie de votre collection.",
                412: "Cette entrée a changé. Rechargez-la et comparez vos modifications.",
                422: "Vérifiez le type, le nom de liste et les supports autorisés.",
                428: "Rechargez cette entrée avant de la modifier.",
            }[exc.status]
            return render_template(
                "personal_entry_form.html",
                film=film,
                values=values,
                editing=bool(entry),
                message=message,
            ), exc.status
        target = _collection_redirect_params(saved)
        if target:
            flash(f"Votre liste « {target['list_name']} » a été mise à jour.")
        else:
            flash("Votre collection a été mise à jour.")
        return redirect(url_for("personal.collection_list", **target), code=303)
    return render_template(
        "personal_entry_form.html", film=film, values=values, editing=bool(entry), message=message
    )


@bp.post("/ma-collection/<entry_id>/retirer")
@signed_in
def delete_entry(entry_id):
    api().delete_entry(token(), entry_id, request.form.get("version", ""))
    flash("Film retiré de cette partie de votre collection.")
    return redirect(url_for("personal.collection_list"), code=303)
