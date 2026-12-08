"""Desktop window: a native macOS window (pywebview, WKWebView) showing one local page.
No web server, no port, no remote content: the page's Content-Security-Policy forbids any fetch."""
from __future__ import annotations

import subprocess
import threading
from pathlib import Path

import webview

from .. import documents, engine, offline
from ..restore import restore

HTML = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")
CLAUDE_URL = "https://claude.ai/new"


class Api:
    def __init__(self):
        self.window = None
        self.model_fn = None
        self.state, self.error = "loading", ""
        threading.Thread(target=self._load, daemon=True).start()

    # ---------------------------------------------------------------- model
    def _load(self):
        if not engine.model_ready():
            self.state = "missing"
            return
        try:
            offline.install()
            self.model_fn = engine.load_model()
            self.state = "ready"
        except Exception as e:
            self.state, self.error = "error", str(e)

    def download_model(self):
        """The only network use, on the user's click. The guard is switched on right after."""
        self.state = "downloading"
        try:
            engine.download_model()
        except Exception as e:
            self.state, self.error = "missing", f"Download failed: {e}"
            return False
        self.state = "loading"
        self._load()
        return True

    def status(self):
        return {"state": self.state, "error": self.error, "attempts": len(offline.attempts),
                "guard": bool(offline._orig)}

    def os_check(self):
        return offline.os_check()

    # ---------------------------------------------------------------- cleaning
    def choose_files(self):
        return list(self.window.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=True,
            file_types=("Documents (*.docx;*.pdf;*.txt;*.md)",)) or [])

    def choose_folder(self):
        r = self.window.create_file_dialog(webview.FileDialog.FOLDER)
        return r[0] if r else ""

    @staticmethod
    def _result(r):
        return {"source": str(r.source), "name": r.source.name, "output": str(r.output),
                "key_path": str(r.key_path), "text": r.text, "spans": r.spans, "key": r.key}

    def clean_paths(self, paths):
        out, errors = [], []
        for p in map(Path, paths):
            try:
                if p.is_dir():
                    res, errs = documents.clean_folder(p, self.model_fn)
                    out += [self._result(r) for r in res]
                    errors += [f"{f.name}: {e}" for f, e in errs]
                else:
                    out.append(self._result(documents.clean_file(p, self.model_fn)))
            except Exception as e:
                errors.append(f"{p.name}: {e}")
        return {"results": out, "errors": errors}

    def clean_pasted(self, text):
        cleaned, spans, key, _lang = documents.clean_text(text, self.model_fn)
        return {"source": "", "name": "Pasted text", "output": "", "key_path": "", "text": cleaned,
                "spans": documents.cleaned_spans(spans), "key": key}

    # ---------------------------------------------------------------- clipboard, Claude, restore
    def copy(self, text):
        subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        return True

    def paste(self):
        return subprocess.run(["pbpaste"], capture_output=True).stdout.decode("utf-8", "replace")

    def copy_and_open_claude(self, text):
        """Copies the cleaned text and asks macOS to open claude.ai in the default browser.
        The browser makes that connection, not this app; nothing is sent until the user pastes."""
        self.copy(text)
        subprocess.run(["open", CLAUDE_URL], check=False)
        return True

    def restore(self, answer, key):
        text, n = restore(answer, key)
        return {"text": text, "n": n}

    def load_key(self):
        r = self.window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Key files (*.key.json)",))
        if not r:
            return None
        import json
        return json.loads(Path(r[0]).read_text(encoding="utf-8"))["key"]

    def reveal(self, path):
        subprocess.run(["open", "-R", path], check=False)


def main():
    api = Api()
    api.window = webview.create_window("Redact for AI", html=HTML, js_api=api, width=1280, height=840,
                                       min_size=(900, 600), text_select=True)
    webview.start(private_mode=True)


if __name__ == "__main__":
    main()
