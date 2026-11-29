"""Build the physical inventory index from the film and its copy projections."""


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
    for number, copy in enumerate(film.get("copies", []), start=1):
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
        group["entries"].append({"copy": copy, "number": number})
    return [*editions.values(), *(unassigned[key] for key in sorted(unassigned))]
