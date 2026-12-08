"""The shared layer around the model (ported from the v3 engine evaluation, Dec 2026).

  1. normalise the text (join "Ros-\\nsi", single line breaks -> spaces, ALL-CAPS -> Title case),
  2. run the model on it and map its spans back to the original text,
  3. propagate: every capitalised occurrence of a found person's name words is masked too,
  4. protect: legal references, public bodies and dates without a birth word are never masked,
  5. exact rules (codice fiscale, P.IVA, IBAN, email, phone, the case's own number), after protection,
  6. one placeholder per person / value.

Span = (start, end, kind). Kinds: PERSON, ORG, LOC, DATE_BIRTH, ID, CONTACT.
Generic dates and amounts are never masked.
"""
from __future__ import annotations

import re
from typing import Callable

from .patterns import (BIRTH_CUE, DATE_LIKE, LEGAL_EXTRA, MIN_WORD, MUST_KEEP, NEVER_NAME, PARTICLES,
                       PUBLIC_BODY, RULES, fold)

KINDS = ("PERSON", "ORG", "LOC", "DATE_BIRTH", "ID", "CONTACT")
PREFIX = {
    "it": {"PERSON": "Persona", "ORG": "Organizzazione", "LOC": "Luogo", "DATE_BIRTH": "DataNascita",
           "ID": "Codice", "CONTACT": "Contatto"},
    "en": {"PERSON": "Person", "ORG": "Organization", "LOC": "Place", "DATE_BIRTH": "BirthDate",
           "ID": "Code", "CONTACT": "Contact"},
}
_RANK = {"ID": 0, "CONTACT": 1, "PERSON": 2, "DATE_BIRTH": 3, "ORG": 4, "LOC": 5}


def rule_spans(text: str):
    out = []
    for kind, rx in RULES:
        for m in rx.finditer(text):
            if kind == "CONTACT" and DATE_LIKE.match(m.group(0).strip()):
                continue
            out.append((m.start(), m.end(), kind))
    return out


# ---------------------------------------------------------------- normalisation with offset map

_CAPS = re.compile(r"\b[A-ZÀ-Ý][A-ZÀ-Ý'’]+\b")


def normalise(text: str):
    """(norm, idx) where norm[i] comes from text[idx[i]]."""
    norm, idx, i, n = [], [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "-" and i + 1 < n and text[i + 1] == "\n" and i > 0 and text[i - 1].isalpha() \
                and i + 2 < n and (text[i + 2].islower() or (text[i - 1].isupper() and text[i + 2].isupper())):
            i += 2  # hyphenated line break inside a word
            continue
        if c == "\n" and not (i + 1 < n and text[i + 1] == "\n") and not (i > 0 and text[i - 1] == "\n"):
            c = " "
        norm.append(c)
        idx.append(i)
        i += 1
    s = _CAPS.sub(lambda m: m.group(0)[0] + m.group(0)[1:].lower(), "".join(norm))
    return s, idx


def map_back(spans, idx, n_orig):
    out = []
    for s, e, k in spans:
        if s >= len(idx) or e <= s:
            continue
        out.append((idx[s], (idx[e - 1] + 1) if e - 1 < len(idx) else n_orig, k))
    return out


# ---------------------------------------------------------------- propagation

def name_words(span_text: str):
    for m in re.finditer(r"[^\W\d_]+", span_text.replace("-\n", "")):
        w = m.group(0)
        if len(w) >= MIN_WORD and fold(w) not in PARTICLES and fold(w) not in NEVER_NAME:
            yield w


def propagate(text: str, spans):
    out = list(spans)
    for w in {w for s, e, k in spans if k == "PERSON" for w in name_words(text[s:e])}:
        for m in re.finditer(rf"(?<![^\W\d_]){re.escape(w)}(?![^\W\d_])", text, re.IGNORECASE):
            if not m.group(0).islower():  # "Costa" the surname, not "costa" the coast
                out.append((m.start(), m.end(), "PERSON"))
    for o in {text[s:e] for s, e, k in spans if k == "ORG" and e - s >= 4}:
        out.extend((m.start(), m.end(), "ORG") for m in re.finditer(re.escape(o), text))
    return out


# ---------------------------------------------------------------- protection

def protect(text, spans):
    """Drop spans that touch a legal reference or a public body; keep a date only with a birth word before it."""
    keep = [(m.start(), m.end()) for rx in (MUST_KEEP, LEGAL_EXTRA, PUBLIC_BODY) for m in rx.finditer(text)]
    out = []
    for sp in spans:
        if any(sp[0] < b and a < sp[1] for a, b in keep):
            continue
        if sp[2] == "DATE_BIRTH" and not BIRTH_CUE.search(text[max(0, sp[0] - 60):sp[0]]):
            continue
        out.append(sp)
    return out


# ---------------------------------------------------------------- overlaps, placeholders, output

def resolve(spans):
    """Merge overlaps: the longer span wins, then kind rank."""
    sp = sorted({(s, e, k) for s, e, k in spans if k in KINDS and e > s},
                key=lambda x: (x[0], -(x[1] - x[0]), _RANK[x[2]]))
    out = []
    for s, e, k in sp:
        if out and s < out[-1][1]:
            ps, pe, pk = out[-1]
            if e > pe:
                out[-1] = (ps, e, pk)
            continue
        out.append((s, e, k))
    return out


def placeholders(text, spans, lang="it"):
    """Same placeholder for the same person; other kinds group by folded string. Returns [(start, end, kind, placeholder)]."""
    groups, counters, out = [], {}, []
    for s, e, k in spans:
        key_words = {fold(w) for w in name_words(text[s:e])} or {fold(text[s:e])}
        ph = None
        for gk, gw, gph in groups:
            # a person joins a group when one name holds the other ("Rossi" in "Mario Rossi"), so
            # "Luigi Rossi" and "Mario Rossi" stay two people
            if gk == k and ((key_words <= gw or gw <= key_words) if k == "PERSON" else gw == key_words):
                ph = gph
                gw |= key_words
                break
        if ph is None:
            counters[k] = counters.get(k, 0) + 1
            ph = f"{PREFIX[lang][k]}_{counters[k]}"
            groups.append((k, set(key_words), ph))
        out.append((s, e, k, ph))
    return out


def render(text, spans_ph):
    parts, last = [], 0
    for s, e, _k, ph in spans_ph:
        parts.append(text[last:s])
        parts.append(ph)
        last = e
    parts.append(text[last:])
    return "".join(parts)


_IT = re.compile(r"\b(?:il|della|che|per|del|sono|nella|degli|alla|questo)\b", re.I)
_EN = re.compile(r"\b(?:the|of|and|that|for|is|was|which|with|this)\b", re.I)


def guess_lang(text: str) -> str:
    sample = text[:20000]
    return "it" if len(_IT.findall(sample)) >= len(_EN.findall(sample)) else "en"


ModelFn = Callable[[str], list]


def find_spans(text: str, model_fn: ModelFn, lang: str | None = None):
    """Full pipeline: model_fn(normalised text) -> [(start, end, kind)].
    Returns [(start, end, kind, placeholder)] on the original text."""
    norm, idx = normalise(text)
    spans = map_back(model_fn(norm), idx, len(text))
    # Dec 8 (after the evaluation): a "person" written wholly in lower case is a role ("gestore", "madre",
    # "responsabile del trattamento"), not a name. Replayed on the public gold sets: 0 extra names leaked.
    spans = [sp for sp in spans if sp[2] != "PERSON" or any(c.isupper() for c in text[sp[0]:sp[1]])]
    spans = propagate(text, resolve(spans))
    spans = protect(text, spans) + rule_spans(text)  # exact rules never hit a citation, so they run after
    return placeholders(text, resolve(spans), lang or guess_lang(text))
