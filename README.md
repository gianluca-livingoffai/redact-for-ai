# Redact for AI

A local anonymizer for **Italian and English** legal and business documents. Clean a contract, a ruling or an email
thread before you paste it into an AI assistant, then put the real names back into the answer. Everything runs on
your Mac: no account, no cloud, no telemetry.

```
your document ──> Redact for AI (on your Mac) ──> cleaned text (Persona_1, Codice_1 ...) ──> the AI
                         │
                         └──> key file in redacted/_private  (stays on your Mac, never sent)

the AI's answer ──> "Put names back" ──> the answer with the real names, on your Mac
```

> Status: **v3 alpha**, macOS first. No detector finds every name: always review the highlighted result, and look
> for what is *not* highlighted.

## What it does

- Cleans **Word** files keeping their formatting (names are replaced inside the existing runs: bold, styles,
  tables, headers, footers, footnotes, comments, text boxes and tracked changes are all covered; author and other
  file properties are cleared), **PDF** files with a text layer (saved as Word), and **.txt / .md**.
- One file, many files, or a **whole folder** (subfolders included).
- The same person gets the same placeholder everywhere in a document (`Mario Rossi`, `ROSSI` and `M. Rossi` all
  become `Persona_1`); placeholders are Italian or English to match the document.
- **Review screen** with every replacement highlighted, and the list of what was replaced.
- **Copy and open Claude**: copies the cleaned text and opens claude.ai in your browser. Paste Claude's answer back
  and **Put names back** restores the real names (it tolerates `persona_1`, `Persona 1`, `Persona\_1`).
- **Proof that nothing went online**, see below.

### What stays readable on purpose

Legal work needs the references. Redact for AI never masks:

- legal references: articles, statutes, codes, precedent citations (`art. 2043 c.c.`, `legge n. 241/1990`,
  `Cons. Stato, sez. V, 13 giugno 2016, n. 2530`, `C-131/12`, `Article 6 § 1`);
- public bodies: courts, ministries, prefectures, agencies, schools (`TAR Lazio`, `Agenzia delle Entrate`, `INPS`);
- dates and amounts (a date is masked only as a date of birth, with a birth word before it).

Always masked by exact rules: codice fiscale, partita IVA, IBAN, email, phone numbers, the case's own file number.

## How well it works

The engine was chosen in a December 2026 evaluation of open models on Italian court rulings and real professional
documents (the evaluation set is not public: it includes client material):

| | Redact for AI v3 | previous version (v2.4) |
|---|---|---|
| Legal references hidden by mistake, per 100 pages | 0.9 | 133 |
| Public bodies hidden by mistake, per 100 pages | about 4 | not measured |
| People left visible | about 2% | under 1% |
| Speed, Mac CPU only | about 6 s per 10 pages | |

v3 trades a little recall for documents that stay usable: the old version hid "art. 46" and similar references
all over the place. Because the result is always reviewed, a missed name gets caught; a document full of hidden
references is useless to the AI.

Engine: [`fastino/gliner2-privacy-filter-PII-multi`](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi)
(Apache-2.0, pinned revision), run on the CPU through a shared layer that normalises the text (line-break joins,
ALL CAPS), propagates each found name to every capitalised occurrence, protects legal references and public bodies,
and applies the exact rules. See [`src/redactforai/layer.py`](src/redactforai/layer.py).

## Install and run (macOS)

Needs [uv](https://docs.astral.sh/uv/). About 1.5 GB of disk for Python packages, plus 1.2 GB for the model.

```bash
git clone https://github.com/gianluca-livingoffai/redact-for-ai.git && cd redact-for-ai
uv sync
uv run redact setup        # downloads the model once (the only time anything goes online)
uv run redact-app          # the desktop window
```

The app can also download the model itself on first start, after you click the button.

### Command line

```bash
uv run redact clean contract.docx            # -> redacted/contract.redacted.docx + redacted/_private/contract.key.json
uv run redact clean ~/Cases/Rossi            # a whole folder -> ~/Cases/Rossi/redacted/
uv run redact restore answer.txt --key redacted/_private/contract.key.json
pbpaste | uv run redact restore - --key redacted/_private/contract.key.json
```

## Proof that nothing goes online

1. After the model is on disk, the app (and the `clean` / `restore` commands) blocks every outgoing connection
   from its own Python code; only this computer (127.0.0.1) is allowed. Every blocked attempt is counted and shown in
   the window header ("Offline. 0 connection attempts blocked").
2. **Verify: list open connections** asks the operating system itself (`lsof`) which internet connections the app's process has
   open. This also covers native code that the Python guard cannot see.
3. The window's page has a Content-Security-Policy of `default-src 'none'`: it cannot load anything from the web.
4. Check it yourself: run `nettop -p <pid>` in Terminal while cleaning, or use a firewall such as LuLu or Little
   Snitch. Or simply turn Wi-Fi off: everything except the one-time model download keeps working.

"Copy and open Claude" asks macOS to open claude.ai in **your browser**; the browser makes that connection, and
nothing is sent until you paste.

The key files (`redacted/_private/*.key.json`) contain the real names in clear text, with permissions set to
owner-only. Keep them on an encrypted disk (FileVault) and never send them with the cleaned file. Text pasted into
the window is cleaned in memory and its key is not saved.

## Known limits

- Scanned PDFs (no text layer) are refused: OCR is not in this version.
- Images, charts and embedded objects inside Word files are not cleaned; custom document properties are not cleared.
- Some brand or product names are taken for people ("Google Search").
- "Giunta regionale" can be taken for a person; a town name used alone for its Comune is masked as a place;
  lower-case "provincia di X" is masked; public-body names containing commas can be partly masked.
- Surnames that appear alone, never next to a first name, can stay visible.
- When one surname belongs to two people, the bare surname gets the placeholder of the first one found.
- Italian and English only. The interface is in English.

## Tests

```bash
uv run pytest
```

The layer's original self-checks, the exact rules, the Word round trip (formatting kept, header and file
properties cleaned), folder and PDF mode, the key and restore, the network guard. The model tests run the real model
on the public sample documents in [`samples/`](samples/SOURCES.md) and are skipped (never faked) when the model is
not downloaded.

## Licence

Apache-2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). The model is downloaded from Hugging Face at setup and is
not part of this repository; it is Apache-2.0 too. Sample documents keep their own terms, see
[samples/SOURCES.md](samples/SOURCES.md).

Made by Gianluca Giuliani ([Living Off AI](https://livingoffai.com)).
