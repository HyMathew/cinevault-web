"""Build the physical inventory index from the film and its copy projections."""

CASE_SUPPORTS = {"blu-ray", "dvd", "vhs"}


def edition_groups(film):
    editions = {
        item["id"]: {
            "anchor": f"edition-{item['id']}",
            "edition": item,
            "support": item["support"],
            "entries": [],
        }
        for item in film.get("editions", [])
    }
    unassigned = {}
    for copy in film.get("copies", []):
        group = editions.get(copy.get("edition_id"))
        if group is None or group["support"] != copy["support"]:
            support = copy["support"]
            group = unassigned.setdefault(
                support,
                {
                    "anchor": f"edition-{support}",
                    "edition": None,
                    "support": support,
                    "entries": [],
                },
            )
        group["entries"].append({"copy": copy})
    groups = [*editions.values(), *(unassigned[key] for key in sorted(unassigned))]
    stock = film.get("availability", {})
    free = stock.get("free_copy_ids")
    free_ids = set(free or ())
    loaned_ids = set(stock.get("loaned_copy_ids", ()))
    known = (
        free is not None
        and stock.get("total") == len(film.get("copies", []))
        and free_ids.issubset(copy["id"] for copy in film.get("copies", []))
    )
    for group in groups:
        group["stock"] = None
        if known:
            free_here = sum(entry["copy"]["id"] in free_ids for entry in group["entries"])
            group["stock"] = (
                max(0, free_here - stock["reserved"]),
                min(free_here, stock["available"]),
            )
        for entry in group["entries"]:
            copy = entry["copy"]
            if copy["id"] in loaned_ids:
                entry["availability"] = "En prêt"
            elif copy["condition"] == "damaged":
                entry["availability"] = "Indisponible · abîmé"
            elif not known:
                entry["availability"] = "À vérifier"
            elif copy["id"] not in free_ids:
                entry["availability"] = "Indisponible"
            elif not stock["reserved"]:
                entry["availability"] = "Disponible en rayon"
            elif stock["available"]:
                entry["availability"] = "En rayon · attribution selon la file"
            else:
                entry["availability"] = "En rayon · priorité à la file"
    entries = (entry for group in groups for entry in group["entries"])
    for number, entry in enumerate(entries, start=1):
        entry["number"] = number
    return groups


def inspectable_editions(groups):
    return [group for group in groups if group["edition"] and group["support"] in CASE_SUPPORTS]


def edition_comparison(groups, left, right):
    choices = {group["edition"]["id"]: group for group in groups if group["edition"]}
    if len(choices) < 2:
        return None
    first = choices.get(left) or next(iter(choices.values()))
    second = choices.get(right)
    if second is None or second is first:
        second = next(group for group in choices.values() if group is not first)
    return {"choices": list(choices.values()), "left": first, "right": second}
