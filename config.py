"""Konfigurasi dan kunci lokal."""

import hashlib
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
WORK = ROOT / "runtime"
HASIL = ROOT / "hasil"
MODEL = WORK / "models" / "qwen.gguf"
MODEL_NAME = "Qwen2.5-1.5B-Instruct Q4_K_M"
MODEL_HASH = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
HOST = "127.0.0.1"
PORT = 8000
LLM_PORT = 18081
MOCK_PORT = 8099
KEY = WORK / "kunci.txt"
INTERNAL = WORK / "internal.txt"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def init_keys():
    WORK.mkdir(exist_ok=True)
    for path in [KEY, INTERNAL]:
        if not path.exists():
            with os.fdopen(
                os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as f:
                f.write(secrets.token_urlsafe(32))


def key(path=KEY):
    secret = path.read_text("ascii").strip()
    if len(secret) < 32 or not secret.isprintable():
        raise ValueError("Kunci tidak valid. Hapus file kunci dan mulai ulang.")
    return secret
