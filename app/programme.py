"""Compose distinct lists from the public catalogue pages already on hand."""

from collections import Counter


def programme(films, archive, spotlight, artwork):
    unique = {film["id"]: film for film in [*archive, *films]}
    shown = {film["id"] for film in spotlight}
    pool = sorted(
        (film for identity, film in unique.items() if identity not in shown),
        key=lambda film: (
            film["annee"],
            film["titre"].casefold(),
            film["realisateur"].casefold(),
            film["id"],
        ),
    )
    available = [film for film in pool if film.get("available_count", 0) > 0][:4]
    remaining = [film for film in pool if film not in available]
    decades = Counter(film["annee"] // 10 * 10 for film in remaining)
    decade = next((period for period in sorted(decades) if decades[period] >= 2), None)
    period_films = [film for film in remaining if film["annee"] // 10 * 10 == decade]
    period_films.sort(
        key=lambda film: not (film.get("poster") or (artwork(film) or {}).get("poster"))
    )
    period_films = period_films[:3]
    remaining = [film for film in remaining if film not in period_films]

    director, director_films = repeated_selection(remaining, "realisateur")
    remaining = [film for film in remaining if film not in director_films]
    genre, genre_films = repeated_selection(remaining, "genres")
    remaining = [film for film in remaining if film not in genre_films]
    return {
        "decade": decade,
        "period_films": period_films,
        "director": director,
        "director_films": director_films,
        "genre": genre,
        "genre_films": genre_films,
        "available": available,
        "selection": remaining[:5],
        "programme_supports": set(
            code for film in unique.values() for code in film["copy_supports"]
        ),
    }


def repeated_selection(films, field):
    groups = {}
    for film in films:
        values = film[field] if field == "genres" else (film[field],)
        for key, label in {value.casefold(): value for value in values if value}.items():
            titles = groups.setdefault(key, (label, []))[1]
            titles.append(film)
    best = max(groups.values(), key=lambda group: len(group[1]), default=("", []))
    if len(best[1]) < 2:
        return "", []
    return best[0], best[1][:3]
