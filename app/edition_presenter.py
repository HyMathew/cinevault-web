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
    entries = (entry for group in groups for entry in group["entries"])
    for number, entry in enumerate(entries, start=1):
        entry["number"] = number
    return groups
