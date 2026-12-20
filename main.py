"""Server AI lokal."""

import argparse
import base64
import secrets
import os
import re
import socket
import subprocess as sp
import sys
import time
import webbrowser
from contextlib import ExitStack
from threading import Lock, Timer

import psutil
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from config import (
    DATA,
    HOST,
    INTERNAL,
    LLM_PORT,
    MOCK_PORT,
    MODEL,
    MODEL_HASH,
    MODEL_NAME,
    PORT,
    ROOT,
    WORK,
    digest,
    init_keys,
    key,
)
from retrieval import answer, approved
from indicators import read_rows
from clients import chat, request, send_all

GPU_LAYERS = 12


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    pertanyaan: str = Field(min_length=1, max_length=400)


def authorized(req, secret):
    auth = req.headers.get("authorization", "")
    basic = base64.b64encode(("demo:" + secret).encode()).decode()
    return any(
        secrets.compare_digest(s.encode(), valid.encode())
        for s, valid in [
            (auth, "Bearer " + secret),
            (auth, "Basic " + basic),
            (req.headers.get("x-api-key", ""), secret),
        ]
    )


def make_app(profile, proc, gpu_info, before):
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    api_key = key()
    docs = approved()
    rows = read_rows()
    index = {r["kode"]: r for r in rows}
    sender = Lock()

    @app.middleware("http")
    async def guard(req: Request, call_next):
        if req.headers.get("host") not in [f"{HOST}:{PORT}", f"localhost:{PORT}"]:
            return JSONResponse({"detail": "Host tidak sesuai."}, 400)
        if not authorized(req, api_key):
            challenge = (
                {"WWW-Authenticate": 'Basic realm="AI Lokal"'}
                if req.url.path == "/"
                else {}
            )
            return JSONResponse(
                {"detail": "API key tidak ada atau salah."}, 401, headers=challenge
            )
        origin = req.headers.get("origin")
        if origin and origin != "http://" + req.headers["host"]:
            return JSONResponse({"detail": "Asal ditolak."}, 403)
        if req.method == "POST":
            if (
                req.headers.get("content-type", "").split(";")[0].lower()
                != "application/json"
            ):
                return JSONResponse({"detail": "Gunakan application/json."}, 415)
            size = req.headers.get("content-length", "")
            if not size.isdigit() or len(size) > 5 or int(size) > 8192:
                return JSONResponse(
                    {"detail": "Ukuran badan permintaan tidak sesuai."}, 413
                )
        res = await call_next(req)
        res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        return res

    @app.exception_handler(RuntimeError)
    async def unavailable(req, exc):
        return JSONResponse(
            {"detail": "Model lokal gagal. Periksa log dan profil perangkat."}, 503
        )

    @app.get("/", response_class=HTMLResponse)
    def home():
        return (ROOT / "demo.html").read_text("utf8")

    @app.get("/v1/status")
    def status():
        p = psutil.Process(proc.pid)
        if proc.poll() is not None:
            raise RuntimeError("Proses berhenti")
        return dict(
            model=MODEL_NAME,
            profil=profile,
            konteks=2048,
            gpu=gpu_info(),
            gpu_awal=before,
            ram_model_mib=round(p.memory_info().rss / 2**20, 1),
            ram_api_mib=round(psutil.Process().memory_info().rss / 2**20, 1),
            pid_model=proc.pid,
        )

    @app.post("/v1/tanya")
    def ask(q: Input):
        start = time.perf_counter()
        result = answer(q.pertanyaan, docs, index)
        return dict(result, ms=round((time.perf_counter() - start) * 1000, 1))

    @app.post("/v1/generasi")
    def generate(q: Input):
        text, timings = chat("Jawab ringkas dalam bahasa Indonesia.", q.pertanyaan)
        return dict(
            teks=text,
            token_per_detik=timings.get("predicted_per_second"),
            token=timings.get("predicted_n"),
            model=MODEL_NAME,
        )

    @app.get("/v1/indikator")
    def get_rows():
        return rows

    @app.post("/v1/kirim")
    def send():
        if not sender.acquire(blocking=False):
            return JSONResponse({"detail": "Pengiriman masih berlangsung."}, 409)
        try:
            result = send_all(rows)
            return JSONResponse(result, 200 if result["sukses"] else 502)
        finally:
            sender.release()

    return app


def gpu_info():
    try:
        line = sp.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used",
                "--format=csv,noheader,nounits",
                "-i",
                "0",
            ],
            timeout=5,
            stderr=sp.DEVNULL,
            text=True,
        ).strip()
        name, total, used = line.split(", ")
        return dict(nama=name, total_mib=int(total), terpakai_mib=int(used))
    except (OSError, ValueError, sp.SubprocessError):
        return None


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()


def wait_ready(proc, port, path):
    for _ in range(180):
        if proc.poll() is not None:
            break
        try:
            if request(port, path, timeout=1)[0] == 200:
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.5)
    raise SystemExit(
        f"Port {port} gagal siap. Periksa runtime/model.log dan driver NVIDIA."
    )


def run(browser=False):
    profile = "hybrid"
    if not MODEL.is_file() or digest(MODEL) != MODEL_HASH:
        raise SystemExit(
            "Model belum tersedia atau SHA-256 salah. Jalankan setup.py."
        )
    init_keys()
    if key() == key(INTERNAL):
        raise SystemExit("Kunci eksternal dan internal harus berbeda.")
    if os.name != "nt":
        raise SystemExit("Versi ini khusus Windows dengan NVIDIA CUDA.")
    exe = WORK / "cuda/llama-server.exe"
    if not exe.exists():
        raise SystemExit("llama-server belum tersedia. Jalankan setup.py.")
    before = gpu_info()
    if before is None:
        raise SystemExit("GPU NVIDIA belum terdeteksi. Periksa driver.")
    print("GPU sebelum model dimuat:", before)
    for port in [PORT, LLM_PORT, MOCK_PORT]:
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
            except OSError:
                raise SystemExit(
                    f"Port {port} sedang dipakai. Tutup proses lama terlebih dahulu."
                )
    with ExitStack() as stack:
        logpath = WORK / "model.log"
        log = stack.enter_context(logpath.open("wb"))
        args = [
            str(exe),
            "-m",
            str(MODEL),
            "-a",
            "qwen-local",
            "--host",
            HOST,
            "--port",
            str(LLM_PORT),
            "--api-key-file",
            str(INTERNAL),
            "--offline",
            "--no-ui",
            "--no-slots",
            "-ngl",
            str(GPU_LAYERS),
            "-c",
            "2048",
            "-np",
            "1",
            "-b",
            "128",
            "-ub",
            "128",
            "-t",
            "4",
            "--fit",
            "off",
            "--log-colors",
            "off",
            "-lv",
            "4",
        ]
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("LLAMA_", "HF_", "GGML_"))
        }
        print("Memuat model lokal, profil", profile, flush=True)
        proc = sp.Popen(args, stdout=log, stderr=sp.STDOUT, env=env)
        stack.callback(stop, proc)
        wait_ready(proc, LLM_PORT, "/health")
        status, _ = request(LLM_PORT, "/v1/chat/completions", {})
        if status != 401:
            raise SystemExit("Pemeriksaan autentikasi model gagal.")
        info = logpath.read_text("utf8", errors="replace")
        ok = re.search(r"offloaded\s+([1-9]\d*)/\d+\s+layers", info, re.I)
        if not ok or "CUDA" not in info:
            raise SystemExit(
                "Offload GPU belum terkonfirmasi. Periksa runtime/model.log dan driver NVIDIA."
            )
        print("Jumlah layer ke GPU:", ok.group(1))
        mock = sp.Popen(
            [sys.executable, str(DATA / "api_tiruan.py")],
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
        )
        stack.callback(stop, mock)
        wait_ready(mock, MOCK_PORT, "/hasil")
        url = f"http://{HOST}:{PORT}/"
        print(
            "Buka",
            url,
            "| pengguna demo | kata sandi di runtime/kunci.txt | Ctrl+C untuk berhenti",
            flush=True,
        )
        if browser:
            Timer(1.5, webbrowser.open, args=(url,)).start()
        uvicorn.run(
            make_app(profile, proc, gpu_info, before),
            host=HOST,
            port=PORT,
            access_log=False,
            log_level="warning",
            proxy_headers=False,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", dest="browser")
    opts = parser.parse_args()
    run(opts.browser)
