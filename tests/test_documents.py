"""Word in and out keeps formatting; text, folder and PDF paths; the key file.
The Word file is built here from a real public document (ECHR case 001-61253, TAB, MIT)."""
import json
import re
from pathlib import Path

import docx
from docx.shared import Pt

from redactforai import documents
from redactforai.restore import restore

SAMPLES = Path(__file__).parent.parent / "samples"
SENTENCE = (SAMPLES / "en" / "echr-001-61253.txt").read_text().split("\n\n")[1]
NAMES = ["John Harding Price", "Mr H. Llewellyn"]


def fake_model(s):
    return [(m.start(), m.end(), "PERSON") for n in NAMES for m in re.finditer(re.escape(n), s)]


def make_docx(path):
    d = docx.Document()
    d.core_properties.author = "John Harding Price"
    d.sections[0].header.paragraphs[0].text = "Case of John Harding Price"
    p = d.add_paragraph()
    a, b = SENTENCE.split("John Harding Price")
    p.add_run(a)
    r1 = p.add_run("John Harding ")  # the name is split over two runs, one bold, one italic
    r1.bold = True
    r1.font.size = Pt(14)
    r2 = p.add_run("Price")
    r2.italic = True
    p.add_run(b)
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "Agent"
    t.cell(0, 1).text = "Mr H. Llewellyn"
    d.add_paragraph("Article 6 § 1 of the Convention applies.")
    d.save(path)


def all_text(path):
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs] + [c.text for row in d.tables[0].rows for c in row.cells]
    return "\n".join(parts + [d.sections[0].header.paragraphs[0].text])


def test_docx_round_trip_keeps_formatting(tmp_path):
    src = tmp_path / "case.docx"
    make_docx(src)
    r = documents.clean_file(src, fake_model)
    assert r.output == tmp_path / "redacted" / "case.redacted.docx"
    text = all_text(r.output)
    assert "Price" not in text and "Llewellyn" not in text and "Harding" not in text
    assert "Article 6 § 1" in text and "United Kingdom" in text
    out = docx.Document(r.output)
    runs = out.paragraphs[0].runs
    ph_run = next(x for x in runs if "Person_1" in x.text)
    assert ph_run.bold and ph_run.font.size == Pt(14)       # placeholder took the name's formatting
    assert any(x.italic for x in runs)                       # the other runs keep theirs
    assert out.core_properties.author == ""
    assert out.sections[0].header.paragraphs[0].text == "Case of Person_1"
    key = json.loads(r.key_path.read_text())
    assert key["key"]["Person_1"]["restore"] == "John Harding Price"
    assert oct(r.key_path.stat().st_mode)[-3:] == "600"
    assert restore("Person_1 should appeal.", key["key"])[0] == "John Harding Price should appeal."


def test_text_and_folder_mode(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.txt").write_text(SENTENCE)
    (tmp_path / "notes.md").write_text(SENTENCE)
    (tmp_path / "skip.xlsx").write_text("x")
    results, errors = documents.clean_folder(tmp_path, fake_model)
    assert not errors and len(results) == 2
    out = tmp_path / "redacted" / "sub" / "a.redacted.txt"
    assert "Price" not in out.read_text() and "Person_1" in out.read_text()
    # running again does not pick up its own output
    results, errors = documents.clean_folder(tmp_path, fake_model)
    assert len(results) == 2


def test_pdf_text_layer_to_word(tmp_path):
    pdf = SAMPLES / "en" / "us-andrew-v-white-604-US-86.pdf"
    r = documents.clean_file(pdf, lambda s: [(m.start(), m.end(), "PERSON") for m in re.finditer("Brenda", s)],
                             tmp_path)
    assert r.output.suffix == ".docx" and "Brenda" not in all_text_plain(r.output)
    assert "Person_1" in r.text


def all_text_plain(path):
    return "\n".join(p.text for p in docx.Document(path).paragraphs)


def test_cleaned_spans_point_at_placeholders():
    text, spans, _key, _lang = documents.clean_text(SENTENCE, fake_model, "en")
    for s, e, _k, ph in documents.cleaned_spans(spans):
        assert text[s:e] == ph
