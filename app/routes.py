import re
import secrets
from collections import Counter
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, uuid4

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from .api_client import APIError
from .atlas import metadata_for, relation_choices
from .edition_presenter import edition_comparison, edition_groups, inspectable_editions
from .forms import list_values, validate, validate_names
from .insights import PREFERRED_GENRE_LENGTH, PREFERRED_GENRE_LIMIT
from .programme import programme

pages = Blueprint("pages", __name__)
ATLAS_QUERY_KEYS = {
    "q",
    "genre",
    "year",
    "support",
    "offset",
    "decade",
    "available",
    "pivot",
    "via",
    "country",
    "duration",
}
SCREENING_QUERY_KEYS = {"genre", "support", "duration", "year", "decade", "available", "offset"}
SCREENING_PAGE_SIZE = 24
MAX_CATALOGUE_OFFSET = 10_000
PROGRAMME_QUERY_KEYS = {"first", "second", "intermission"}
INTERMISSION_CHOICES = (0, 5, 10, 15, 20)
CATALOGUE_QUERY_KEYS = {
    "q",
    "genre",
    "year",
    "support",
    "sort",
    "limit",
    "offset",
    "decade",
    "director",
    "view",
    "display",
}


def inventory_return_to(raw):
    fallback = url_for("pages.catalogue", view="manage", _anchor="catalogue-results")
    try:
        if not raw or any(ord(char) < 32 or ord(char) == 127 for char in raw):
            return fallback
        target = urlsplit(raw)
        if target.scheme or target.netloc or target.path != url_for("pages.catalogue"):
            return fallback
        pairs = parse_qsl(
            target.query, keep_blank_values=True, max_num_fields=len(CATALOGUE_QUERY_KEYS)
        )
        query = dict(pairs)
        if (
            query.get("view") != "manage"
            or len(query) != len(pairs)
            or query.keys() - CATALOGUE_QUERY_KEYS
            or query.get("display") not in (None, "posters", "list")
            or target.fragment not in ("", "catalogue-results")
        ):
            return fallback
        return url_for("pages.catalogue", _anchor=target.fragment or None, **query)
    except ValueError:
        return fallback


def inventory_detail_url(film_id, *, anchor):
    supplied = request.args.getlist("return_to")
    context = inventory_return_to(supplied[0]) if len(supplied) == 1 else None
    return url_for(
        "pages.detail",
        film_id=film_id,
        return_to=context,
        _anchor=anchor
        if context or anchor.startswith("edition-") or anchor == "editions"
        else None,
    )


def api():
    return current_app.extensions["cinevault_api"]


def enterprise():
    return current_app.config["ENTERPRISE_ENABLED"] is True


def require_manager():
    if enterprise() and (not g.user or g.user["role"] not in ("manager", "admin")):
        abort(403)


def auth_token():
    return request.cookies.get("cinevault_auth", "")


@pages.get("/")
def home():
    if enterprise():
        demo = current_app.extensions.get("cinevault_demo_media")
        result = api().search(
            include_posters=True, include_availability=True, limit=18, sort="-year"
        )
        films = result["films"]
        archive = []
        if demo or result["total"] > len(films) >= result["limit"]:
            try:
                archive = api().search(include_availability=True, limit=12, sort="year")["films"]
            except APIError as exc:
                if exc.status != 429 and not 500 <= exc.status < 600:
                    raise
                current_app.logger.info(
                    "Le lot chronologique de l’accueil est temporairement indisponible."
                )
        featured = None
        if demo:
            candidates = films
            if not any(film["id"] == demo["featured_id"] for film in films):
                candidates = api().search(q=demo["featured_title"], limit=5)["films"]
            featured = next(
                (
                    film
                    for film in candidates
                    if film["id"] == demo["featured_id"] and demo["for_film"](film)
                ),
                None,
            )
        if featured is None:
            featured = next((film for film in films if film.get("poster")), None)
        spotlight = [featured] if featured else []
        if demo:
            illustrated = [
                film
                for film in films
                if (not featured or film["id"] != featured["id"])
                and (media := demo["for_film"](film))
                and media.get("backdrop")
            ]
            heritage_feature = next(
                (
                    film
                    for film in archive
                    if film["annee"] < 1950
                    and (media := demo["for_film"](film))
                    and media.get("backdrop")
                ),
                None,
            )
            spotlight.extend(illustrated[:2])
            if heritage_feature and all(film["id"] != heritage_feature["id"] for film in spotlight):
                spotlight.append(heritage_feature)
        elif featured:
            spotlight.extend(
                film for film in films if film["id"] != featured["id"] and film.get("poster")
            )
        spotlight = spotlight[:4]
        selected = request.args.get("spotlight")
        featured = next((film for film in spotlight if film["id"] == selected), featured)
        return render_template(
            "enterprise_home.html",
            **result,
            featured=featured,
            spotlight=spotlight,
            **programme(films, archive, spotlight, current_app.jinja_env.globals["demo_media_for"]),
        )
    films = api().list()
    return render_template("home.html", films=films)


@pages.get("/explorer")
def explorer():
    if not enterprise():
        abort(404)
    if set(request.args) - ATLAS_QUERY_KEYS or any(
        len(request.args.getlist(key)) != 1 for key in request.args
    ):
        abort(422)
    query = {key: value for key, value in request.args.items() if value}
    decade = query.get("decade")
    available = query.get("available")
    duration = query.get("duration")
    country = query.get("country", "").strip().casefold()
    pivot_id = query.get("pivot")
    via = query.get("via")
    if decade and (
        not decade.isascii()
        or not decade.isdecimal()
        or len(decade) != 4
        or not 1880 <= int(decade) <= 2100
        or int(decade) % 10
    ):
        abort(422)
    if (available and available != "1") or (duration and duration not in ("20", "45", "90", "120")):
        abort(422)
    if len(country) > 80 or (via and not pivot_id):
        abort(422)
    pivot, choices, relationship = None, {}, None
    if pivot_id:
        try:
            if str(UUID(pivot_id)) != pivot_id:
                abort(422)
        except ValueError:
            abort(422)
        pivot = api().atlas_pivot(pivot_id)
        choices = relation_choices(pivot)
        via = via or next(iter(choices))
        relationship = choices.get(via)
        if relationship is None:
            abort(422)
        query["via"] = via
    support = query.get("support")
    parameters = {
        key: query[key] for key in ("q", "genre", "year", "support", "offset") if key in query
    }
    conflicting_filter = False
    if relationship:
        _, value, field = relationship
        old_value = query.get(field)
        conflicting_filter = bool(old_value and old_value.strip().casefold() != value.casefold())
        parameters[field] = value
        if decade and field != "decade":
            parameters["decade"] = decade
    result = api().search(
        include_availability=True,
        include_posters=True,
        sort="year",
        limit=100,
        **({"include_availability_by_support": True} if support else {}),
        **parameters,
    )
    if conflicting_filter:
        result = {**result, "films": [], "total": 0}
    films = [film for film in result["films"] if film["id"] != pivot_id]
    stock = availability_for(films, support)
    unknown_stock = any(count is None for count in stock.values())
    if available:
        films = [film for film in films if stock[film["id"]]]
    artwork = current_app.jinja_env.globals["demo_media_for"]
    metadata = {film["id"]: metadata_for(film, artwork) for film in films}
    excludes_metadata = 0
    if country or duration:
        excludes_metadata = sum(
            bool((country and not value["country"]) or (duration and value["runtime"] is None))
            for value in metadata.values()
        )
        films = [
            film
            for film in films
            if (not country or (metadata[film["id"]]["country"] or "").casefold() == country)
            and (not duration or 0 < (metadata[film["id"]]["runtime"] or 0) <= int(duration))
        ]
    counts = Counter(film["annee"] // 10 * 10 for film in films)
    periods = range(min(counts), max(counts) + 10, 10) if counts else ()
    decades = {}
    for film in films:
        period = film["annee"] // 10 * 10
        if not decade or period == int(decade):
            decades.setdefault(period, []).append(film)
    return render_template(
        "directors_explorer.html",
        **result,
        decades=decades,
        query=query,
        counts=counts,
        stock=stock,
        unknown_stock=unknown_stock,
        pivot=pivot,
        choices=choices,
        relationship=relationship,
        neighbors=films,
        metadata=metadata,
        excludes_metadata=excludes_metadata,
        periods=periods,
        peak=max(counts.values(), default=0),
        filtered_count=len(films),
        overview_complete=result["offset"] == 0 and result["total"] <= result["limit"],
    )


def availability_for(films, support):
    if support:
        return {film["id"]: film.get("availability_by_support", {}).get(support) for film in films}
    return {film["id"]: film.get("available_count") for film in films}


@pages.get("/seance")
def screening():
    if not enterprise():
        abort(404)
    if set(request.args) - SCREENING_QUERY_KEYS or any(
        len(request.args.getlist(key)) != 1 for key in request.args
    ):
        abort(422)
    query = {key: value for key, value in request.args.items() if value}
    offset_value = query.pop("offset", "0")
    if not re.fullmatch(r"[0-9]{1,5}", offset_value) or int(offset_value) > MAX_CATALOGUE_OFFSET:
        abort(422)
    offset = int(offset_value)
    if offset and not query:
        abort(422)
    duration = query.get("duration")
    available = query.get("available")
    support = query.get("support")
    decade = query.get("decade")
    if duration and duration not in ("20", "45", "90", "120"):
        abort(422)
    if available and available != "1":
        abort(422)
    if decade and (
        not decade.isascii()
        or len(decade) != 4
        or not decade.isdecimal()
        or not 1880 <= int(decade) <= 2100
        or int(decade) % 10
    ):
        abort(422)
    matches = []
    unknown_duration = 0
    stock = {}
    runtimes = {}
    previous_offset = next_offset = None
    range_end = total = 0
    if query:
        result = api().search(
            include_availability=True,
            include_posters=True,
            sort="-year",
            limit=SCREENING_PAGE_SIZE,
            offset=offset,
            **({"include_availability_by_support": True} if support else {}),
            **{
                key: value
                for key, value in query.items()
                if key in ("genre", "support", "year", "decade")
            },
        )
        total = result["total"]
        range_end = min(total, offset + len(result["films"]))
        following = offset + SCREENING_PAGE_SIZE
        if offset:
            last_page = ((max(total, 1) - 1) // SCREENING_PAGE_SIZE) * SCREENING_PAGE_SIZE
            previous_offset = max(0, min(offset - SCREENING_PAGE_SIZE, last_page))
        if following < total and following <= MAX_CATALOGUE_OFFSET:
            next_offset = following
        artwork = current_app.jinja_env.globals["demo_media_for"]
        stock = availability_for(result["films"], support)
        for film in result["films"]:
            if available and not stock[film["id"]]:
                continue
            runtime = metadata_for(film, artwork)["runtime"]
            if duration and runtime is None:
                unknown_duration += 1
                continue
            if not duration or runtime <= int(duration):
                matches.append(film)
                runtimes[film["id"]] = runtime
    return render_template(
        "final_screening.html",
        query=query,
        matches=matches,
        stock=stock,
        runtimes=runtimes,
        unknown_stock=any(count is None for count in stock.values()),
        unknown_duration=unknown_duration,
        offset=offset,
        previous_offset=previous_offset,
        next_offset=next_offset,
        range_end=range_end,
        total=total,
    )


@pages.get("/seance/programme")
def screening_programme():
    if not enterprise():
        abort(404)
    if set(request.args) - PROGRAMME_QUERY_KEYS or any(
        len(request.args.getlist(key)) != 1 for key in request.args
    ):
        abort(422)
    raw_intermission = request.args.get("intermission") or "10"
    if raw_intermission not in {str(minutes) for minutes in INTERMISSION_CHOICES}:
        abort(422)
    intermission = int(raw_intermission)
    result = api().search(include_posters=True, sort="title", limit=100)
    films = result["films"]
    by_id = {film["id"]: film for film in films}
    first_id, second_id = request.args.get("first", ""), request.args.get("second", "")
    if bool(first_id) != bool(second_id) or (
        first_id and (first_id not in by_id or second_id not in by_id)
    ):
        abort(422)
    same_title = bool(first_id) and first_id == second_id
    if same_title and len(films) < 2:
        abort(422)
    artwork = current_app.jinja_env.globals["demo_media_for"]
    runtimes = {film["id"]: metadata_for(film, artwork)["runtime"] for film in films}
    entries, known_total, form_error, status = [], None, None, 200
    if same_title:
        form_error = (
            f"Choisissez deux films différents : « {by_id[first_id]['titre']} » "
            "est sélectionné pour les deux projections."
        )
        status = 422
    elif first_id:
        r1, r2 = runtimes[first_id], runtimes[second_id]
        known_total = r1 + intermission + r2 if r1 is not None and r2 is not None else None
        spans = (
            ((0, r1), (r1 + intermission, known_total))
            if known_total is not None
            else ((None, None), (None, None))
        )
        entries = [
            {
                "ordinal": ordinal,
                "film": by_id[fid],
                "runtime": runtimes[fid],
                "start": start,
                "end": end,
            }
            for ordinal, fid, (start, end) in zip(("01", "02"), (first_id, second_id), spans)
        ]
    return (
        render_template(
            "screening_programme.html",
            films=films,
            runtimes=runtimes,
            entries=entries,
            first_id=first_id,
            second_id=second_id,
            intermission=intermission,
            intermission_choices=INTERMISSION_CHOICES,
            known_total=known_total,
            form_error=form_error,
            overview_complete=result["total"] <= result["limit"],
        ),
        status,
    )


@pages.get("/films")
def catalogue():
    if enterprise():
        if set(request.args) - CATALOGUE_QUERY_KEYS or any(
            len(request.args.getlist(key)) != 1 for key in request.args
        ):
            abort(422)
        query = request.args.to_dict()
        view = query.get("view", "member")
        display = query.get("display")
        if view not in ("member", "manage") or display not in (None, "posters", "list"):
            abort(422)
        if view == "manage":
            require_manager()
        api_query = {key: value for key, value in query.items() if key not in ("view", "display")}
        support = query.get("support")
        result = api().search(
            include_posters=True,
            include_availability=True,
            **api_query,
            **({"include_availability_by_support": True} if support else {}),
        )
        demo = current_app.extensions.get("cinevault_demo_media")
        illustrated = any(
            film.get("poster")
            or (demo and (media := demo["for_film"](film)) and media.get("poster"))
            for film in result["films"]
        )
        return render_template(
            "enterprise_catalogue.html",
            **result,
            query=query,
            stock=availability_for(result["films"], support),
            poster_grid=display == "posters" or (display is None and illustrated),
            management_view=view == "manage",
        )
    q = request.args.get("q", "").strip()
    support = request.args.get("support", "")
    return render_template("catalogue.html", films=api().list(q, support), q=q, support=support)


@pages.get("/recherche/films")
def quick_search():
    if not enterprise():
        abort(404)
    values = request.args.getlist("q")
    if set(request.args) != {"q"} or len(values) != 1:
        abort(422)
    query = values[0].strip()
    if not 2 <= len(query) <= 200 or len(query.casefold()) > 200:
        abort(422)
    result = api().search(q=query, limit=5)
    catalogue_url = url_for("pages.catalogue", q=query)
    films = result["films"][:5]
    poster_ids = [film["id"] for film in films if film.get("external_source")]
    posters = api().posters(poster_ids) if poster_ids else {}
    demo = current_app.extensions.get("cinevault_demo_media")
    suggestions = []
    for film in films:
        suggestion = {
            "title": film["titre"],
            "year": film["annee"],
            "director": film["realisateur"],
            "url": url_for("pages.detail", film_id=film["id"], return_to=catalogue_url),
        }
        media = demo["for_film"](film) if demo else None
        if media and media.get("poster"):
            file = media["poster"]["variants"][0]["path"]
            suggestion["poster_url"] = url_for("demo_asset", filename=file)
        elif poster := posters.get(film["id"]):
            suggestion["poster_url"] = poster["image_url"]
        suggestions.append(suggestion)
    response = jsonify(films=suggestions, total=result["total"])
    response.headers["Cache-Control"] = "no-store"
    return response


@pages.get("/films/<film_id>")
def detail(film_id):
    catalogue_url = url_for("pages.catalogue")
    home_url = url_for("pages.home")
    discover_url = url_for("insights.discover") if enterprise() else None
    atlas_url = url_for("pages.explorer")
    paths = {
        home_url: ("Retour au programme", set()),
        catalogue_url: ("Retour au catalogue", CATALOGUE_QUERY_KEYS),
        atlas_url: ("Retour à l’Atlas", ATLAS_QUERY_KEYS),
        url_for("pages.screening"): ("Retour à la séance", SCREENING_QUERY_KEYS),
        url_for("pages.screening_programme"): (
            "Retour à la feuille de cabine",
            PROGRAMME_QUERY_KEYS,
        ),
    }
    if discover_url:
        paths[discover_url] = ("Retour aux suggestions", {"genre"})
    return_to = request.args.get("return_to", catalogue_url)
    return_label = paths[catalogue_url][0]
    management_view = False
    try:
        target = urlsplit(return_to)
        destination = (
            paths.get(target.path) if enterprise() or target.path == catalogue_url else None
        )
        returning_to_discover = target.path == discover_url
        fields_limit = len(destination[1]) if destination else 9
        if returning_to_discover:
            fields_limit = PREFERRED_GENRE_LIMIT
        pairs = parse_qsl(target.query, keep_blank_values=True, max_num_fields=fields_limit)
        keys = [key for key, _ in pairs]
        valid_parameters = len(keys) == len(set(keys))
        if target.path == home_url:
            anchor_is_valid = re.fullmatch(
                r"programme-film-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",
                target.fragment,
            )
        elif returning_to_discover:
            anchor_is_valid = target.fragment in ("", "suggestions")
            valid_parameters = bool(g.user) and all(
                0 < len(value) <= PREFERRED_GENRE_LENGTH and value.isprintable()
                for _, value in pairs
            )
        elif target.path == catalogue_url and dict(pairs).get("view") == "manage":
            anchor_is_valid = target.fragment in ("", "catalogue-results")
        elif target.path == atlas_url:
            anchor_is_valid = not target.fragment or (
                bool(dict(pairs).get("pivot")) and target.fragment == f"atlas-film-{film_id}"
            )
        elif target.path == url_for("pages.screening"):
            anchor_is_valid = target.fragment in ("", "screening-results")
        elif enterprise() and target.path == catalogue_url:
            anchor_is_valid = target.fragment in ("", f"catalogue-film-{film_id}")
        else:
            anchor_is_valid = not target.fragment
        valid_return = (
            len(request.args.getlist("return_to")) <= 1
            and not any(ord(char) < 32 or ord(char) == 127 for char in return_to)
            and not target.scheme
            and not target.netloc
            and anchor_is_valid
            and destination is not None
            and valid_parameters
            and not set(keys) - destination[1]
            and dict(pairs).get("view", "member") in ("member", "manage")
            and dict(pairs).get("display") in (None, "posters", "list")
        )
        if enterprise() and valid_return and dict(pairs).get("view") == "manage":
            management_view = bool(g.user and g.user["role"] in ("manager", "admin"))
            valid_return = management_view
        if valid_return:
            return_label = "Retour à l’inventaire" if management_view else destination[0]
    except ValueError:
        valid_return = False
    if not valid_return:
        return_to = catalogue_url
    film = api().inventory_work(auth_token(), film_id) if management_view else None
    if film is None:
        film = api().get(film_id, include_related=True) if enterprise() else api().get(film_id)
    if film is None:
        abort(404)
    own_reservations = {"reservations": [], "positions": {}, "ready_ids": [], "open_loan_ids": {}}
    own_loans = []
    if enterprise() and g.user:
        own_loans = api().loans(
            auth_token(), scope="mine", movie_id=film_id, status="open", limit=1
        )["loans"]
        own_reservations = api().reservations(
            auth_token(), status="waiting", scope="mine", movie_id=film_id
        )
    inventory = edition_groups(film) if enterprise() else []
    comparison = edition_comparison(
        inventory, request.args.get("compare_a"), request.args.get("compare_b")
    )
    return render_template(
        "enterprise_detail.html" if enterprise() else "detail.html",
        film=film,
        own_reservations=own_reservations,
        own_loans=own_loans,
        return_to=return_to,
        return_label=return_label,
        management_view=management_view,
        edition_inventory=inventory,
        edition_comparison=comparison,
        edition_inspection=inspectable_editions(inventory),
    )


@pages.route("/films/nouveau", methods=["GET", "POST"])
@pages.route("/films/<film_id>/modifier", methods=["GET", "POST"])
def film_form(film_id=None):
    require_manager()
    template = "enterprise_movie_form.html" if enterprise() else "form.html"
    editing = film_id is not None
    film = api().get(film_id) if editing and request.method == "GET" else {}
    if editing and request.method == "GET" and film is None:
        abort(404)
    values = dict(film)
    values.setdefault("acteurs", [""])
    if enterprise():
        values.setdefault("genres", [""])
    errors = {}
    message = None
    if enterprise() and request.method == "GET" and request.args.get("metadata_id"):
        try:
            metadata = api().metadata_detail(auth_token(), request.args["metadata_id"])["film"]
        except APIError as exc:
            if exc.status not in (422, 429, 503):
                raise
            message = "La proposition externe est indisponible. Vos données restent présentes ; vous pouvez continuer manuellement."
        else:
            values.update(
                {
                    key: value
                    for key, value in {
                        "titre": metadata["title"],
                        "annee": metadata["year"],
                        "realisateur": metadata["director"],
                        "acteurs": metadata["actors"],
                        "genres": metadata["genres"],
                    }.items()
                    if value
                }
            )
            if not values.get("synopsis"):
                values["synopsis"] = metadata["description"]
            values["external_id"] = metadata["id"]
            message = "Proposition Wikidata préremplie. Vérifiez les champs et complétez le résumé avant enregistrement."
    if request.method == "POST":
        values = request.form.to_dict()
        list_fields = {"acteurs": 120} | ({"genres": 80} if enterprise() else {})
        for name, limit in list_fields.items():
            values[name] = list_values(request.form, name, limit)
        if "list_action" in request.form:
            actions = request.form.getlist("list_action")
            parts = actions[0].split(":")
            if len(actions) != 1 or len(parts) not in (2, 3) or parts[1] not in list_fields:
                abort(422)
            operation, name = parts[:2]
            if operation == "add" and len(parts) == 2:
                if len(values[name]) >= 30:
                    errors[name] = "La liste ne peut pas dépasser 30 éléments."
                else:
                    values[name].append("")
            elif (
                operation == "remove"
                and len(parts) == 3
                and 1 <= len(parts[2]) <= 2
                and parts[2].isascii()
                and parts[2].isdecimal()
                and int(parts[2]) < len(values[name])
            ):
                values[name].pop(int(parts[2]))
            else:
                abort(422)
            return render_template(
                template, editing=editing, values=values, errors=errors, message=None
            ), 422 if errors else 200
        form_data = dict(values)
        if enterprise() and editing:
            form_data["support"] = "autre"
        data, errors = validate(form_data)
        if enterprise():
            data["genres"], valid_genres = validate_names(values["genres"], 80)
            if not valid_genres:
                errors["genres"] = "Indiquez au plus 30 genres de 80 caractères."
            if request.form.get("clear_external") == "1":
                data["external_id"] = None
            elif request.form.get("external_id"):
                data["external_id"] = request.form["external_id"]
        if not errors:
            try:
                if enterprise():
                    result = (
                        api().update(
                            film_id,
                            data,
                            token=auth_token(),
                            version=request.form.get("version", ""),
                        )
                        if editing
                        else api().create(data, token=auth_token())
                    )
                else:
                    result = api().update(film_id, data) if editing else api().create(data)
            except APIError as exc:
                if enterprise() and exc.status in (401, 403):
                    raise
                if exc.status == 404:
                    abort(404)
                if enterprise() and exc.status in (409, 412, 428, 429):
                    if exc.status == 429:
                        return render_template(
                            template,
                            editing=editing,
                            values=values,
                            errors={},
                            message="Le fournisseur limite les demandes. Vos champs sont conservés ; réessayez plus tard.",
                        ), 429
                    message = (
                        "Ce film existe déjà."
                        if exc.status == 409
                        else "Ce film a changé. Vos champs sont conservés ; rechargez sa fiche et comparez les modifications avant de réessayer."
                    )
                    return render_template(
                        template, editing=editing, values=values, errors={}, message=message
                    ), exc.status
                if exc.status == 422:
                    errors = exc.fields
                    message = str(exc)
                else:
                    message = "Le service de données est indisponible. Vos champs sont conservés ; vérifiez le résultat avant de réessayer."
                    return render_template(
                        template, editing=editing, values=values, errors=errors, message=message
                    ), 503
            else:
                flash("Film enregistré.")
                return redirect(url_for("pages.detail", film_id=result["id"]), code=303)
        return render_template(
            template, editing=editing, values=values, errors=errors, message=message
        ), 422
    return render_template(template, editing=editing, values=values, errors=errors, message=message)


@pages.route("/films/<film_id>/supprimer", methods=["GET", "POST"])
def delete(film_id):
    require_manager()
    film = api().get(film_id)
    if film is None:
        abort(404)
    if request.method == "POST":
        if enterprise():
            api().delete(film_id, token=auth_token(), version=request.form.get("version", ""))
        else:
            api().delete(film_id)
        flash("Film supprimé.")
        return redirect(url_for("pages.catalogue"), code=303)
    return render_template("delete.html", film=film)


@pages.route("/films/<film_id>/editions/nouvelle", methods=["GET", "POST"])
@pages.route("/films/<film_id>/editions/<edition_id>/modifier", methods=["GET", "POST"])
def edition_form(film_id, edition_id=None):
    if not enterprise():
        abort(404)
    require_manager()
    film = api().get(film_id)
    if film is None:
        abort(404)
    editions = film.get("editions", [])
    existing = next((item for item in editions if item["id"] == edition_id), None)
    if edition_id and existing is None:
        abort(404)
    values, version = existing or {}, film["_etag"]
    message, status = None, 200
    if request.method == "POST":
        values = {
            key: request.form.get(key, "").strip()
            for key in ("label", "support", "publisher", "publication_year", "ean")
        }
        version = request.form.get("version", "")
        label, support, year = values["label"], values["support"], values["publication_year"]
        if (
            not label
            or support not in ("dvd", "blu-ray", "vhs", "autre")
            or (year and (len(year) != 4 or not year.isascii() or not year.isdecimal()))
        ):
            message, status = "Vérifiez le libellé, le support et l’année.", 422
        else:
            updated = {
                "id": edition_id or str(uuid4()),
                "label": label,
                "support": support,
                **{field: values[field] for field in ("publisher", "ean") if values[field]},
            }
            if year:
                updated["publication_year"] = int(year)
            replacement = (
                [updated if item["id"] == edition_id else item for item in editions]
                if edition_id
                else [*editions, updated]
            )
            try:
                api().update(
                    film_id, {**film, "editions": replacement}, token=auth_token(), version=version
                )
            except APIError as exc:
                if exc.status not in (409, 412, 422, 428, 503):
                    raise
                details = exc.fields.get("editions") if exc.status == 422 else None
                message, status = details or str(exc), exc.status
            else:
                return redirect(
                    inventory_detail_url(film_id, anchor=f"edition-{updated['id']}"),
                    code=303,
                )
    return render_template(
        "enterprise_edition_form.html",
        film=film,
        values=values,
        version=version,
        editing=edition_id is not None,
        detail_url=inventory_detail_url(film_id, anchor="editions"),
        message=message,
    ), status


@pages.route("/films/<film_id>/exemplaires/nouveau", methods=["GET", "POST"])
@pages.route("/films/<film_id>/exemplaires/<copy_id>/modifier", methods=["GET", "POST"])
def copy_form(film_id, copy_id=None):
    if not enterprise():
        abort(404)
    require_manager()
    film = api().get(film_id)
    if film is None:
        abort(404)
    detail_url = inventory_detail_url(
        film_id,
        anchor=f"exemplaire-{copy_id}" if copy_id else "editions-title",
    )
    values = (
        api().copy(copy_id) if copy_id else {"support": "", "location": "", "condition": "unknown"}
    )
    if not copy_id:
        values["operation_key"] = secrets.token_urlsafe(32)
    if copy_id and values["movie_id"] != film_id:
        abort(404)
    message = None
    if request.method == "POST":
        values = request.form.to_dict()
        if not copy_id and not values.get("operation_key"):
            abort(400, description="Rouvrez le formulaire avant de créer un exemplaire.")
        data = {k: request.form.get(k, "") for k in ("support", "location", "condition")}
        if film.get("editions") and "edition_id" in request.form:
            data["edition_id"] = request.form["edition_id"] or None
        try:
            if copy_id:
                api().update_copy(auth_token(), copy_id, data, request.form.get("version", ""))
            else:
                api().create_copy(
                    auth_token(),
                    {"movie_id": film_id, **data},
                    operation_key=values["operation_key"],
                )
        except APIError as exc:
            if exc.status not in (422, 409, 412, 428, 503):
                raise
            message = {
                422: str(exc),
                409: "Ce formulaire a déjà servi avec d’autres valeurs. Vérifiez la fiche puis ouvrez un nouveau formulaire.",
                412: "Cet exemplaire a changé. Rechargez-le avant de réessayer.",
                428: "Rechargez cet exemplaire avant de réessayer.",
                503: "Le résultat n’a pas pu être confirmé. Vos champs sont conservés ; vérifiez la fiche avant de réessayer.",
            }[exc.status]
            return render_template(
                "enterprise_copy_form.html",
                film=film,
                values=values,
                editing=bool(copy_id),
                message=message,
                detail_url=detail_url,
            ), exc.status
        return redirect(detail_url, code=303)
    return render_template(
        "enterprise_copy_form.html",
        film=film,
        values=values,
        editing=bool(copy_id),
        message=message,
        detail_url=detail_url,
    )


@pages.post("/films/<film_id>/exemplaires/<copy_id>/supprimer")
def delete_copy(film_id, copy_id):
    if not enterprise():
        abort(404)
    require_manager()
    copy = api().copy(copy_id)
    if copy["movie_id"] != film_id:
        abort(404)
    api().delete_copy(auth_token(), copy_id, request.form.get("version", ""))
    return redirect(inventory_detail_url(film_id, anchor="editions-title"), code=303)


@pages.get("/page-simple")
def simple():
    return render_template("simple.html")


@pages.get("/health")
def health():
    return {"status": "ok"}
