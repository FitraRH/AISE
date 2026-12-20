"""Unduh model dan runtime."""

import os
import platform
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

from config import MODEL, MODEL_HASH, WORK, digest, init_keys

BASE = "https://github.com/ggml-org/llama.cpp/releases/download/b13385/"
WEIGHTS = (
    "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/"
    "qwen2.5-1.5b-instruct-q4_k_m.gguf"
)
ASSETS = [
    ('llama-b13385-bin-win-cuda-12.4-x64.zip', 'f2cf227a24a7664f54cf96e8919499819a1b34decce31d54c074979702f567b7'),
    ('cudart-llama-bin-win-cuda-12.4-x64.zip', '8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6'),
]


def fetch(url, path, checksum):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and digest(path) == checksum:
        print("Sudah terverifikasi:", path.name)
        return
    part = path.with_suffix(path.suffix + ".part")
    size = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(
        url, headers={"Range": f"bytes={size}-"} if size else {}
    )
    print("Mengunduh", path.name)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            append = size and response.status == 206
            with part.open("ab" if append else "wb") as f:
                while chunk := response.read(2**20):
                    f.write(chunk)
                    print(f"\r{f.tell() / 1e6:.1f} MB", end="", flush=True)
    except urllib.error.HTTPError as e:
        if e.code == 416:
            part.unlink(missing_ok=True)
        raise
    print()
    if digest(part) != checksum:
        part.unlink()
        raise RuntimeError("SHA-256 berbeda. Unduhan ditolak, ulangi persiapan.")
    part.replace(path)


def setup():
    if os.name != "nt":
        raise SystemExit("Versi Hybrid ini khusus Windows.")
    if platform.machine().lower() not in ("amd64", "x86_64") or sys.maxsize < 2**32:
        raise SystemExit("Gunakan Python x64.")
    dest = WORK / "cuda"
    dest.mkdir(parents=True, exist_ok=True)
    for name, sha in ASSETS:
        archive = WORK / "unduhan" / name
        fetch(BASE + name, archive, sha)
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                filename = Path(member.filename).name
                if filename.lower().endswith(".dll") or filename == "llama-server.exe":
                    with z.open(member) as src, (dest / filename).open("wb") as out:
                        shutil.copyfileobj(src, out)
    if not (dest / "llama-server.exe").exists():
        raise SystemExit("llama-server tidak ditemukan setelah ekstraksi.")
    fetch(WEIGHTS, MODEL, MODEL_HASH)
    init_keys()
    print("Persiapan selesai. Kunci ada di runtime/kunci.txt.")


if __name__ == "__main__":
    setup()
