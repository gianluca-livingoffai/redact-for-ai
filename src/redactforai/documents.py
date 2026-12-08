"""Read documents, clean them, write the cleaned copy and the local key.

Word (.docx): every paragraph of every text part (body, tables, headers, footers, footnotes,
endnotes, comments, text boxes, tracked insertions and deletions) is cleaned in place, inside its
runs, so the formatting stays. File properties (author, title...) are cleared.
.txt / .md: cleaned as text. PDF: the text layer is read and the cleaned text is saved as Word.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from . import layer
from .restore import build_key

SUPPORTED = {".docx", ".txt", ".md", ".pdf"}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_TEXT_TAGS = (W + "t", W + "delText")
_CHAR_TAGS = {W + "tab": "\t", W + "br": "\n", W + "cr": "\n"}
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
PARA_SEP = "\n\n"  # keeps paragraphs apart through normalisation


@dataclass
class Result:
    source: Path
    output: Path | None
    key_path: Path | None
    text: str                      # cleaned text (what goes to the AI)
    spans: list = field(default_factory=list)  # [(start, end, kind, placeholder)] on the cleaned text
    key: dict = field(default_factory=dict)
    lang: str = "it"


def clean_text(text: str, model_fn, lang: str | None = None):
    """-> (cleaned text, spans on the original text, key, lang)."""
    lang = lang or layer.guess_lang(text)
    sp = layer.find_spans(text, model_fn, lang)
    return layer.render(text, sp), sp, build_key(text, sp), lang


def cleaned_spans(spans):
    """Placeholder positions in the cleaned text (for highlighting)."""
    out, shift = [], 0
    for s, e, k, ph in spans:
        out.append((s + shift, s + shift + len(ph), k, ph))
        shift += len(ph) - (e - s)
    return out


# ---------------------------------------------------------------- Word

def _own_nodes(p):
    """Text nodes of paragraph p, not of paragraphs nested in it (text boxes)."""
    out = []
    for n in p.iter(*_TEXT_TAGS, *_CHAR_TAGS):
        a = n.getparent()
        while a is not None and a.tag != W + "p":
            a = a.getparent()
        if a is p:
            out.append(n)
    return out


def _node_text(n):
    return (n.text or "") if n.tag in _TEXT_TAGS else _CHAR_TAGS[n.tag]


def _replace_in_runs(nodes, spans):
    """spans: [(start, end, placeholder)] in paragraph offsets, applied right to left."""
    pos, segs = 0, []
    for n in nodes:
        t = _node_text(n)
        segs.append((n, pos, pos + len(t)))
        pos += len(t)
    for s, e, ph in sorted(spans, reverse=True):
        first = True
        for n, a, b in segs:
            if b <= s or a >= e:
                continue
            if n.tag not in _TEXT_TAGS:  # a tab or line break inside a span stays: it holds no text
                continue
            t = n.text or ""
            ls, le = max(s, a) - a, min(e, b) - a
            n.text = t[:ls] + (ph if first else "") + t[le:]
            n.set(_XML_SPACE, "preserve")
            first = False


def clean_docx(path: Path, model_fn, out_path: Path):
    import docx
    doc = docx.Document(str(path))
    # pass 1: the whole document's text, so a person gets one placeholder everywhere
    paras, texts = [], []
    roots = _xml_parts_list(doc)
    for _part, root in roots:
        for p in root.iter(W + "p"):
            nodes = _own_nodes(p)
            if nodes:
                paras.append(nodes)
                texts.append("".join(_node_text(n) for n in nodes))
    full = PARA_SEP.join(texts)
    cleaned, spans, key, lang = clean_text(full, model_fn)
    # pass 2: write each span back into its paragraph's runs
    starts, pos = [], 0
    for t in texts:
        starts.append(pos)
        pos += len(t) + len(PARA_SEP)
    per_para = [[] for _ in texts]
    for s, e, _k, ph in spans:
        for i, a in enumerate(starts):
            b = a + len(texts[i])
            if s < b and a < e:  # a span crossing paragraphs is cut, each piece replaced
                per_para[i].append((max(s, a) - a, min(e, b) - a, ph))
    for nodes, sp in zip(paras, per_para):
        if sp:
            _replace_in_runs(nodes, sp)
    for part, root in roots:
        if not hasattr(part, "_element"):
            part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    cp = doc.core_properties
    for attr in ("author", "last_modified_by", "title", "subject", "keywords", "comments", "category",
                 "content_status", "identifier", "version"):
        setattr(cp, attr, "")
    doc.save(str(out_path))
    return cleaned, spans, key, lang


def _xml_parts_list(doc):
    """[(part, root)] for every WordprocessingML XML part."""
    out = []
    for part in doc.part.package.iter_parts():
        ct = part.content_type
        if not ct.startswith("application/vnd.openxmlformats-officedocument.wordprocessingml.") or not ct.endswith("+xml"):
            continue
        root = part._element if hasattr(part, "_element") else etree.fromstring(part.blob)
        out.append((part, root))
    return out


def text_to_docx(text: str, out_path: Path):
    import docx
    doc = docx.Document()
    for block in text.split("\n"):
        doc.add_paragraph(block)
    doc.save(str(out_path))


def pdf_text(path: Path) -> str:
    from pypdf import PdfReader
    pages = [(p.extract_text() or "") for p in PdfReader(str(path)).pages]
    if not "".join(pages).strip():
        raise ValueError(f"{path.name}: no text layer (a scan). Scanned PDFs are not supported yet.")
    return PARA_SEP.join(pages)


# ---------------------------------------------------------------- one file, a folder

def output_paths(src: Path, out_dir: Path):
    ext = ".docx" if src.suffix.lower() in (".pdf", ".docx") else src.suffix
    return out_dir / f"{src.stem}.redacted{ext}", out_dir / "_private" / f"{src.stem}.key.json"


def clean_file(src: Path, model_fn, out_dir: Path | None = None) -> Result:
    src = Path(src)
    ext = src.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"{src.name}: unsupported file type (use .docx, .pdf, .txt or .md)")
    out_dir = Path(out_dir) if out_dir else src.parent / "redacted"
    out, key_path = output_paths(src, out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if ext == ".docx":
        cleaned, spans, key, lang = clean_docx(src, model_fn, out)
    else:
        text = pdf_text(src) if ext == ".pdf" else src.read_text(encoding="utf-8")
        cleaned, spans, key, lang = clean_text(text, model_fn)
        text_to_docx(cleaned, out) if ext == ".pdf" else out.write_text(cleaned, encoding="utf-8")
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(json.dumps({"source": src.name, "lang": lang, "key": key}, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    key_path.chmod(0o600)
    return Result(src, out, key_path, cleaned, cleaned_spans(spans), key, lang)


def clean_folder(folder: Path, model_fn, out_dir: Path | None = None, on_file=None):
    """Every supported file in the folder and its subfolders. Returns (results, errors)."""
    folder = Path(folder)
    out_dir = Path(out_dir) if out_dir else folder / "redacted"
    results, errors = [], []
    for f in sorted(folder.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in SUPPORTED or f.name.startswith(("~$", ".")) \
                or out_dir in f.parents:
            continue
        try:
            r = clean_file(f, model_fn, out_dir / f.parent.relative_to(folder))
            results.append(r)
        except Exception as e:  # one bad file must not stop the folder
            errors.append((f, str(e)))
        if on_file:
            on_file(f, len(results), len(errors))
    return results, errors
