"""Text patterns: what must stay readable, what is always masked.

Ported from the v3 engine evaluation (Dec 2026). The public-body list and the citation grammar
were written from Italian and English citation forms, not from any client document.
"""
from __future__ import annotations

import re
import unicodedata


def fold(s: str) -> str:
    """Accent- and case-insensitive key."""
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


# Name particles and short words never count as a name word on their own.
PARTICLES = {"di", "de", "del", "della", "da", "dal", "lo", "la", "van", "von", "der", "den",
             "le", "du", "dos", "das", "mc", "mac", "st", "san", "santa", "jr", "sr"}
MIN_WORD = 3

# Capitalised legal words that are never names on their own (propagation skips them).
NEVER_NAME = {fold(w) for w in """
Ricorrente Ricorrenti Resistente Resistenti Tribunale Corte Codice Parte Parti Avvocato Avv Dott Sig Signor
Signora Presidente Consigliere Giudice Regione Comune Provincia Stato Ministero Repubblica Italia Italiana
Consiglio Sezione Ufficio Società Banca Studio Legale Applicant Applicants Court Government State Judge
Mr Mrs Ms Dr Article Section Convention Chamber President Registrar
""".split()}

# ---------------------------------------------------------------- always masked (exact rules)

_OMO = "[0-9LMNPQRSTUV]"
RULES = [
    ("ID", re.compile(rf"\b[A-Z]{{6}}{_OMO}{{2}}[ABCDEHLMPRST]{_OMO}{{2}}[A-Z]{_OMO}{{3}}[A-Z]\b")),  # codice fiscale
    ("ID", re.compile(r"\b(?:IT\s?)?\d{11}\b")),                                                       # partita IVA
    ("ID", re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}(?:[ ]?[A-Z0-9]{1,4})?\b")),            # IBAN
    ("CONTACT", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),                                      # email
    ("CONTACT", re.compile(r"(?<![\d/.])(?:\+\d{2}[\s.]?)?(?:3\d{2}|0\d{1,3})[\s./-]?\d{3,4}[\s./-]?\d{3,4}(?![\d/])")),  # phone
    # the case's own numbers only (R.G., reg. ric., ricorso numero, application no.); precedent and
    # statute citations ("legge n. 241/1990", "sentenza n. 1234/2020") must stay readable
    ("ID", re.compile(r"(?i)\b(?:r\.\s?g\.|reg\.\s?ric\.?|ricorso\s+(?:numero|n\.)\s*(?:di\s+registro\s+generale\s+)?|application\s+no\.|applications\s+nos\.)\s*(?:n\.\s*)?\d{1,7}/\d{2,4}\b")),
    ("ID", re.compile(r"\b\d{2,7}/(?:19|20)\d{2}\s+REG\.?\s*(?:PROV|RIC)")),                          # TAR "01234/2024 REG.PROV.COLL."
]
DATE_LIKE = re.compile(r"^\d{1,2}[./-]\d{1,2}[./-]\d{2,4}$")

# ---------------------------------------------------------------- never masked

# Articles, statutes, codes, amounts.
MUST_KEEP = re.compile(
    r"\b(?:artt?\.?\s*\d+[\w\-]*(?:\s*,?\s*(?:comma|co\.|c\.)\s*\d+)?|d\.?\s?lgs\.?(?:\s*n\.)?\s*\d*(?:/\d{2,4})?|"
    r"d\.?\s?p\.?\s?r\.?(?:\s*n\.)?\s*\d*(?:/\d{2,4})?|d\.?\s?l\.(?:\s*n\.)?\s*\d+(?:/\d{2,4})?|"
    r"l(?:egge|\.)\s*(?:n\.\s*)?\d+(?:/\d{2,4})?|codice\s+\w+|c\.c\.|c\.p\.c?\.|c\.p\.a\.|"
    r"(?:sentenza|ordinanza|decisione|sent\.|ord\.)\s+(?:n\.\s*)?\d+(?:/\d{2,4})?|"
    r"(?:cons\.\s*st(?:ato)?\.?|cass\.|c\.\s?cost\.|t\.a\.r\.|tar)\b[^;\n]{0,40}?n\.\s*\d+(?:/\d{2,4})?|"
    r"rules?\s+\d+|section\s+\d+|article\s+\d+|§\s*\d+)\b|(?:€|eur|euro|\$|usd)\s?\d[\d.,]*|\d[\d.,]*\s?(?:€|euro|eur)\b",
    re.IGNORECASE)

_MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
_DATE = rf"\d{{1,2}}\s+(?:{_MONTHS})\s+\d{{4}}|\d{{1,2}}[./]\d{{1,2}}[./]\d{{2,4}}"
# Precedent citations: court + date/number, sections, EU case numbers, citation lists, acts cited by number.
LEGAL_EXTRA = re.compile(
    r"(?:\b(?:cons(?:iglio)?\.?\s*(?:di\s+)?st(?:ato)?\.?|c\.\s?d\.\s?s\.|cass(?:azione)?\.?|"
    r"corte\s+(?:cost(?:ituzionale)?|di\s+cassazione|di\s+giustizia|edu|europea|dei\s+conti|d['’]appello|di\s+appello)|"
    r"c\.\s?cost\.|cgue|t\.\s?a\.\s?r\.|tar|ad(?:unanza)?\.?\s*plen(?:aria)?\.?|sez(?:ione)?\.?)"
    rf"[^;]{{0,90}}?(?:n\.\s*\d+(?:/\d{{2,4}})?(?:\s+del\s+\d{{4}})?|(?:{_DATE})(?:\s*,?\s*n\.\s*\d+(?:/\d{{2,4}})?)?)"
    r"|\bsez(?:ione)?\.?\s*(?:[IVX]+|\d+|lav\.?|un\.?|giurisd\.?)\b"
    r"|\bn\.\s*\d+(?:/\d{2,4}|\s+del\s+(?:\d{1,2}\s+\w+\s+)?\d{4})"
    r"|\b[CT][-‑–]\d+/\d{2}\b|\b(?:ECLI:)?EU:[CT]:\d{4}:\d+\b"  # EUR-Lex writes C‑131/12 with U+2011
    rf"|(?:\b[IVX]+\s*,\s*)?(?:{_DATE})\s*,?\s*n\.\s*\d+(?:/\d{{2,4}})?"
    r"|\b(?:legge|l\.\s?r\.|d\.\s?g\.\s?r\.|delib(?:era|erazione)|determin(?:a|azione)|decreto|provvedimento|"
    r"ordinanza|sentenza|sent\.|nota|circolare|regolamento|dpcm|d\.\s?m\.)\b[^;\n]{0,50}?n\.\s*[A-Z]{0,2}\d+(?:/\d{2,4})?"
    rf"(?:\s+del\s+(?:{_DATE}|\d{{4}}))?"
    r"|\bnn\.\s*\d+(?:/\d{2,4})?(?:\s*(?:,|e)\s*\d+(?:/\d{2,4})?)*"
    r"|\b\d{1,5}/(?:19|20)\d{2}\b)",
    re.IGNORECASE)

# Public bodies stay readable (courts, ministries, prefectures, agencies, schools...).
# Comune/Regione/Provincia are case-sensitive heads, so "residente nel comune di X" stays a place (masked).
_PB_HEAD = (r"(?:(?i:tribunale(?:\s+amministrativo\s+regionale)?|t\.\s?a\.\s?r\.|corte\s+(?:costituzionale|di\s+cassazione|"
            r"d['’]\s?appello|di\s+appello|dei\s+conti|di\s+giustizia|europea|edu|suprema)|consiglio\s+di\s+stato|"
            r"c\.\s?g\.\s?a\.\s?r\.\s?s\.|minister[oi]|prefettura|questura|procura(?:\s+della\s+repubblica)?|"
            r"agenzia\s+delle\s+entrate(?:[-\s]+riscossione)?|agente\s+della\s+riscossione|inps|inail|"
            r"avvocatura(?:\s+(?:generale|distrettuale))?\s+dello\s+stato|sportello\s+unico|ispettorato|"
            r"consiglio\s+dei\s+ministri|presidenza\s+del\s+consiglio|presidente\s+del\s+consiglio\s+dei\s+ministri|"
            r"parlamento|senato|camera\s+dei\s+deputati|garante|autorità|conferenza\s+(?:stato|unificata|delle\s+regioni)|"
            r"registro\s+delle\s+imprese|camera\s+di\s+commercio|unione\s+europea|commissione\s+europea|"
            r"azienda\s+sanitaria|guardia\s+di\s+finanza|banca\s+d['’]italia|direzione\s+regionale|"
            r"tribunale\s+(?:amministrativo|regionale\s+di\s+giustizia\s+amministrativa)|avvocatura|arpa\w*|consip|"
            r"liceo|istituto|scuola|universit[àa]|ufficio\s+(?:scolastico|territoriale|provinciale|regionale|del\s+registro)|"
            r"ragioneria|genio\s+civile|prefetto|questore|s\.\s?u\.\s?a\.|stazione\s+unica\s+appaltante|asl)"
            r"|\bTAR\b|\bMEF\b|\bASL\b|\bANAC\b|\bAdER\b|Comune|Regione|Provincia(?:\s+autonoma)?|COMUNE|REGIONE|PROVINCIA)")
_PB_LOWER = (r"amministrativ[oa]|regionale|classico|scientifico|tecnico|professionale|superiore|provinciale|"
             r"territoriale|distrettuale|generale|civile|sezione|staccata|sede|scolastico|statale|comprensivo|spa|s\.p\.a\.")
PUBLIC_BODY = re.compile(
    r"\b" + _PB_HEAD + r"(?:[ \t]*(?:\n[ \t]*)?(?:di|del|della|dello|dei|delle|degli|dell['’]|d['’]|per\s+(?:il|la|le|l['’])|per|e\s+delle|e\s+della|e|[-–])"
    r"[ \t]*(?:\n[ \t]*)?[A-ZÀ-Ý][\w'’.-]*|[ \t]+[A-ZÀ-Ý][\w'’.-]*"
    # known lower-case words, a quoted name, a dash, a number (no commas: a comma may start a person's name)
    r"|[ \t]+(?:" + _PB_LOWER + r")\b|[ \t]*[“\"][^”\"\n]{1,60}[”\"]|[ \t]+[-–](?=[ \t])|[ \t]+\d{1,4}\b){0,8}")

# A date is masked only as a birth date, with one of these words just before it.
BIRTH_CUE = re.compile(r"(?i)\b(?:nat[oaie]|nascita|born|birth|d\.o\.b)\b")
