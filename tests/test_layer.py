"""The shared layer. The first tests are the evaluation harness's own self-checks, ported as they were."""
import re

from redactforai import layer
from redactforai.layer import normalise, protect, rule_spans


def fake_model(name):
    return lambda s: [(m.start(), m.end(), "PERSON") for m in re.finditer(name, s)]


def test_protect_keeps_citations_and_birth_cue_dates():
    c = "Cons. Stato, sez. V, 13 giugno 2016, n. 2530; C-166/20; Mario Rossi, nato il 3 marzo 1980."
    kept = protect(c, [(21, 35, "DATE_BIRTH"), (0, 11, "ORG"), (46, 54, "ID"), (56, 67, "PERSON"),
                       (77, 89, "DATE_BIRTH")])
    assert kept == [(56, 67, "PERSON"), (77, 89, "DATE_BIRTH")]


def test_public_body_kept_but_lowercase_comune_is_a_place():
    pb = "La Prefettura di Ancona ha respinto; residente nel comune di Ancona."
    assert protect(pb, [(3, 23, "ORG"), (61, 67, "LOC")]) == [(61, 67, "LOC")]


def test_normalise_joins_hyphenated_caps_name():
    t = "Il sig. MARIO ROS-\nSI, c.f. RSSMRA80A01H501U, tel. 333 1234567.\nRossi firma. La costa."
    n, _ = normalise(t)
    assert "Mario Rossi" in n


def test_pipeline_masks_name_everywhere_and_keeps_common_noun():
    t = "Il sig. MARIO ROS-\nSI, c.f. RSSMRA80A01H501U, tel. 333 1234567.\nRossi firma. La costa."
    sp = layer.find_spans(t, fake_model("Mario Rossi"), "it")
    out = layer.render(t, sp)
    assert "ROS" not in out and "Rossi" not in out and "RSSMRA" not in out and "1234567" not in out
    assert "costa" in out and out.count("Persona_1") == 2


def test_article_reference_never_masked():
    assert protect("ex art. 46 e Rossi", [(3, 10, "ID"), (15, 20, "PERSON")]) == [(15, 20, "PERSON")]


def test_rules_leave_dates_and_citations_alone():
    assert not rule_spans("nato il 12.03.1980")
    assert not rule_spans("ai sensi della legge n. 241/1990 e della sentenza n. 1234/2020")
    assert rule_spans("R.G. n. 1234/2024")
    assert rule_spans("ricorso numero di registro generale 5606 del 2025") == []


def test_rules_mask_identifiers():
    t = "IBAN IT60X0542811101000000123456, email mario.rossi@example.com, P.IVA 01234567890"
    kinds = sorted(k for _s, _e, k in rule_spans(t))
    assert kinds.count("ID") >= 2 and "CONTACT" in kinds


# ---------------------------------------------------------------- added after the evaluation

def test_eu_case_number_with_nonbreaking_hyphen_is_protected():
    t = "sentenza Rijkeboer, C‑553/07"
    assert protect(t, [(18, 26, "ID")]) == []


def test_lowercase_role_is_not_a_person():
    t = "il gestore del motore di ricerca"
    sp = layer.find_spans(t, lambda s: [(3, 10, "PERSON")], "it")
    assert sp == []


def test_two_people_sharing_a_surname_get_two_placeholders():
    t = "Mario Costeja González e F. González Díaz. Poi M. Costeja González."
    names = ["Mario Costeja González", "F. González Díaz", "M. Costeja González"]
    fn = lambda s: [(s.index(n), s.index(n) + len(n), "PERSON") for n in names]
    out = layer.render(t, layer.find_spans(t, fn, "it"))
    assert out.startswith("Persona_1 e Persona_2. Poi Persona_1."), out


def test_language_guess_sets_placeholder_language():
    assert layer.guess_lang("The applicant was born in the city of London and the court held") == "en"
    assert layer.guess_lang("Il ricorrente è nato nella città e il tribunale della sezione") == "it"
