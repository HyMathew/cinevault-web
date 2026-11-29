"""Relationship filters sourced from the selected public catalogue record."""


def relation_choices(film):
    director = film["realisateur"]
    decade = str(film["annee"] // 10 * 10)
    choices = {
        "decade": ("Même décennie", decade, "decade"),
    }
    if director:
        choices["director"] = ("Même réalisation", director, "director")
    for field, values, label in (
        ("actor", film["acteurs"], "Interprète en commun"),
        ("genre", film["genres"], "Genre en commun"),
    ):
        for value in dict.fromkeys(values):
            if value:
                choices[f"{field}:{value}"] = (label, value, field)
    return choices


def metadata_for(film, media_for):
    media = media_for(film) or {}
    country, runtime = media.get("country"), media.get("runtime")
    return {
        "country": country if type(country) is str and country.strip() else None,
        "runtime": runtime if type(runtime) is int and runtime > 0 else None,
    }
