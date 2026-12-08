"""The key (placeholder -> real value) and putting the real values back into an AI's answer."""
from __future__ import annotations

import re


def build_key(text: str, spans) -> dict:
    """{placeholder: {"kind", "forms": [as written], "restore": the fullest form}}."""
    key: dict = {}
    for s, e, k, ph in spans:
        form = " ".join(text[s:e].split())
        entry = key.setdefault(ph, {"kind": k, "forms": []})
        if form not in entry["forms"]:
            entry["forms"].append(form)
    for entry in key.values():
        # the fullest form: most words, then longest ("Mario Rossi" over "ROSSI")
        entry["restore"] = max(entry["forms"], key=lambda f: (len(f.split()), len(f)))
    return key


_PH = re.compile(r"\b([A-Za-z]+)\\?[_ ](\d+)\b")


def restore(answer: str, key: dict) -> tuple[str, int]:
    """Replace every placeholder of the key found in the answer, tolerating the small changes an AI
    makes ("persona_1", "Persona 1", "Persona\\_1"). Returns (text, replacements)."""
    lookup = {ph.lower(): v["restore"] for ph, v in key.items()}
    n = 0

    def sub(m):
        nonlocal n
        val = lookup.get(f"{m.group(1).lower()}_{m.group(2)}")
        if val is None:
            return m.group(0)
        n += 1
        return val
    return _PH.sub(sub, answer), n
