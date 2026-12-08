# Redact for AI v3 (open source): status

Local repo: `~/Developer/redact-v3`. Public on GitHub since Dec 8, 2026 (Gianluca: "publish it as redact-for-ai,
public"): https://github.com/gianluca-livingoffai/redact-for-ai. Each further push needs his go.

## Dec 8, 2026: first version built

What exists:
- Engine: `fastino/gliner2-privacy-filter-PII-multi` pinned at revision `1cb4166`, `gliner2==2.2.0`, CPU.
  Model at `~/Library/Application Support/Redact for AI/models/` (downloaded Dec 8 by `redact setup`).
- Shared layer ported from the private evaluation repo (`harness/layers.py`, public-body + must-keep patterns from
  `harness/score.py`, gliner2 runner from `harness/candidates.py`): `src/redactforai/{patterns,layer,engine}.py`.
- Port parity checked: the eval's stored gliner2 model spans replayed through the new layer give exactly the eval
  numbers on the public gold sets (rulings 0.70 legal + 4.88 public / 100 p, 6/272 people leaked; Corte cost
  3.11 + 22.80, 0/32; EDGAR 0 + 0, 0/10). The private client set was not used or read.
- Word in/out (all text parts, formatting kept, properties cleared), PDF text layer -> Word, .txt/.md, folder mode,
  key files (`redacted/_private/*.key.json`, mode 600), restore.
- Network guard (Python sockets + DNS) with counter, macOS `lsof` check, page CSP `default-src 'none'`.
- Desktop window (pywebview): clean files / folder / pasted text, review with highlights, "Copy and open Claude",
  "Put names back", one-click model download when missing.
- CLI: `redact setup | clean | restore`.
- Tests: 22, all pass (`uv run pytest`, about 30 s with the model).
- Samples (real, public): CJEU C-131/12 Google Spain (IT), two ECHR cases from TAB (EN), Andrew v. White (US PD PDF).

Checked by running:
- `redact clean` on all four samples: 0 connection attempts, 0 open internet sockets.
- The real app window driven through its page (pywebview bridge): model ready, Google Spain cleaned (41 replaced,
  167 highlights), restore of a pasted answer correct, header "Offline. 0 connection attempts blocked."
- Layout checked in a browser with recorded results. Not seen as a native screenshot (no screen-recording
  permission in this session): Gianluca should open `uv run redact-app` once and look.

Changes from the evaluated engine (logged on purpose):
1. A "person" span written wholly in lower case is dropped ("gestore", "madre", "responsabile del trattamento").
   Replayed on the public gold sets: no extra leak, no change in hidden refs. NOT checked on the private client set, which is
   where lower-case names (emails, signatures) live: the eval session can replay it there.
2. Same-person grouping: a name joins a group only when one name contains the other ("Rossi" in "Mario Rossi"),
   so "F. González Díaz" no longer shares a placeholder with "Mario Costeja González". Placeholders only; masking
   unchanged.
3. EU case numbers written with a non-breaking hyphen (EUR-Lex "C‑131/12") are protected like "C-131/12".
4. Placeholders in English for English documents (Person_1), Italian otherwise (Persona_1).

Changes from the proposal:
- Word footnotes, comments, text boxes and tracked changes are cleaned instead of refused.
- The page CSP allows 'unsafe-eval' (the pywebview bridge needs it); network loads stay blocked.

## Dec 8, later: first look by Gianluca
- His screenshot was taken while the model was loading (about 20 s at start; the model is already on this Mac).
- Fixed from it: status dot amber while loading, green only when ready and offline, grey otherwise; a line says
  why the buttons are off; restore note explains Persona_1 (Italian) vs Person_1 (English); "Check with macOS"
  renamed "Verify: list open connections" with a tooltip. Checked in the real window, both states.

## Before publishing (Gianluca)
- [ ] Look at the app once it has loaded, and try one document (`uv run redact-app`).
- [x] Published Dec 8 as `gianluca-livingoffai/redact-for-ai`, public, Apache-2.0 detected by GitHub.
- [x] Commit author kept as `Gianluca Giuliani <gianluca@livingoffai.com>` (same as the vault). If the public history
      should use a GitHub no-reply address instead, change it before the first push (history is local only).
- [ ] Sample terms: ECHR judgment reuse and the EU source line were not checked on the courts' own pages.
- [ ] Optional: replay change 1 on the private client set in the eval repo.

## Next (after the OSS application)
- Known gaps: "Giunta regionale" as a person, bare town names for the Comune, lower-case "provincia di X",
  public-body names with commas, surname-only names leaking, brand names as persons ("Google Search").
- Optional local LLM second check (Gemma 4 E4B, yes/no on uncertain spans; `harness/llm_check.py` variant b).
- OCR for scanned PDFs (licences cleared in the eval: Tesseract, RapidOCR).
- A signed .app (needs an Apple developer account: spend, ask first), Windows, Italian interface.
