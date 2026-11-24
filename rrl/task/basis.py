"""Locate each declared quotation in the instruction or a case-card field."""


def _leaves(path, value):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, (list, dict)):
        for key, child in (value.items() if isinstance(value, dict) else enumerate(value)):
            yield from _leaves(f"{path}.{key}", child)


def concordance(data):
    fields = dict(_leaves("case_card", data["case_card"]))
    fields["instruction"] = data["instruction"]
    synonyms = data.get("basis_synonyms", {})
    if not isinstance(synonyms, dict) or not all(isinstance(s, str) and s.strip()
                                                 for pair in synonyms.items() for s in pair):
        raise ValueError("basis_synonyms must map nonempty phrases to literal quotations")
    for row in data["conditions"]:
        basis = row.get("basis")
        quote = synonyms.get(basis, basis)
        field = next((key for key, text in fields.items() if isinstance(quote, str)
                      and quote.strip() and quote in text), None)
        yield dict(ok=bool(field), condition=row["name"], basis=basis, quote=quote, field=field)
