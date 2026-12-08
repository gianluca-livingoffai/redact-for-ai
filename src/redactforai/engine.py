"""The model: fastino/gliner2-privacy-filter-PII-multi (Apache-2.0), run locally on the CPU."""
from __future__ import annotations

import os
from pathlib import Path

MODEL_REPO = "fastino/gliner2-privacy-filter-PII-multi"
MODEL_REVISION = "1cb4166094dc58fa8d836429f060d6c95f62b495"  # pinned: the build measured in the Dec 2026 evaluation
APP_DIR = Path(os.environ.get("REDACT_HOME", Path.home() / "Library" / "Application Support" / "Redact for AI"))
MODEL_DIR = APP_DIR / "models" / "gliner2-privacy-filter-PII-multi"

LABELS = {
    "person": "PERSON", "full_name": "PERSON", "first_name": "PERSON", "last_name": "PERSON",
    "date_of_birth": "DATE_BIRTH", "address": "LOC", "street_address": "LOC", "city": "LOC",
    "email": "CONTACT", "phone_number": "CONTACT", "tax_id": "ID", "national_id_number": "ID",
    "iban": "ID", "bank_account": "ID",
}
THRESHOLD = 0.5
CHUNK, OVERLAP = 1200, 150  # characters; the model reads short windows


def model_ready() -> bool:
    return (MODEL_DIR / "model.safetensors").exists() and (MODEL_DIR / "config.json").exists()


def download_model() -> Path:
    """The one network action: fetch the pinned model from Hugging Face. Only on an explicit user request."""
    from huggingface_hub import snapshot_download
    snapshot_download(MODEL_REPO, revision=MODEL_REVISION, local_dir=str(MODEL_DIR),
                      allow_patterns=["*.json", "*.safetensors", "README.md"])
    return MODEL_DIR


def load_model():
    """Returns model_fn(text) -> [(start, end, kind)]. Never touches the network."""
    if not model_ready():
        raise FileNotFoundError(f"Model not found in {MODEL_DIR}. Run `redact setup` once to download it.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    from gliner2 import GLiNER2
    torch.set_num_threads(max(1, min(8, (os.cpu_count() or 4) - 1)))
    model = GLiNER2.from_pretrained(str(MODEL_DIR))
    labels = list(LABELS)

    def run(text: str):
        out, i = [], 0
        while i < len(text):
            res = model.extract_entities(text[i:i + CHUNK], labels, threshold=THRESHOLD, include_spans=True)
            for lab, items in res.get("entities", {}).items():
                for it in items:
                    out.append((i + it["start"], i + it["end"], LABELS[lab]))
            if i + CHUNK >= len(text):
                break
            i += CHUNK - OVERLAP
        return out
    return run
