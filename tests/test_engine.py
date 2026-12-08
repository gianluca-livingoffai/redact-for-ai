"""The real model on the real public samples. Skipped (never faked) when the model is not downloaded."""
from pathlib import Path

import pytest

from redactforai import documents, engine, offline

SAMPLES = Path(__file__).parent.parent / "samples"
pytestmark = pytest.mark.skipif(not engine.model_ready(), reason="model not downloaded: run `redact setup`")


@pytest.fixture(scope="module")
def model_fn():
    offline.install()
    yield engine.load_model()
    offline.uninstall()


@pytest.mark.parametrize("name, gone, kept", [
    ("en/echr-001-61253.txt", ["Harding", "Price", "Lowe"], ["Article 27 § 1", "United Kingdom"]),
    ("en/echr-001-79346.txt", ["Wassdahl"], ["Article 6", "Sweden"]),
    ("it/cjeu-C-131-12-google-spain.txt", ["Costeja", "Skouris", "Jääskinen"],
     ["C‑131/12", "95/46", "articolo\xa0267\xa0TFUE", "Corte"]),
])
def test_names_gone_references_kept(model_fn, name, gone, kept):
    text = (SAMPLES / name).read_text()
    cleaned, _spans, _key, _lang = documents.clean_text(text, model_fn)
    for w in gone:
        assert w not in cleaned, w
    for w in kept:
        assert w in cleaned, w


def test_no_network_during_a_run(model_fn):
    documents.clean_text((SAMPLES / "en" / "echr-001-61253.txt").read_text(), model_fn)
    assert offline.attempts == []
    assert offline.os_check() == []
