"""Klien HTTP lokal."""

import hashlib
import json
import random
import time
from http.client import HTTPConnection, HTTPException

from indicators import payload
from config import HOST, INTERNAL, LLM_PORT, MOCK_PORT, PORT, key

TRANSPORT = (OSError, HTTPException)


def request(port, path, body=None, token=None, headers=None, timeout=60):
    if port not in (PORT, MOCK_PORT, LLM_PORT) or not path.startswith("/"):
        raise ValueError("Tujuan tidak diizinkan.")
    conn = HTTPConnection(HOST, port, timeout=timeout)
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = "Bearer " + token
    try:
        conn.request(
            "GET" if body is None else "POST",
            path,
            None if body is None else json.dumps(body).encode(),
            h,
        )
        res = conn.getresponse()
        raw = res.read()
        return res.status, json.loads(raw) if raw else None
    finally:
        conn.close()


def chat(system, prompt, limit=96, grammar=None):
    body = {
        "model": "qwen-local",
        "temperature": 0,
        "seed": 42,
        "max_tokens": limit,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    if grammar:
        body["grammar"] = grammar
    try:
        status, data = request(LLM_PORT, "/v1/chat/completions", body, key(INTERNAL))
        if status != 200:
            raise RuntimeError("Inferensi lokal ditolak atau belum siap.")
        return data["choices"][0]["message"]["content"].strip(), data.get("timings", {})
    except (OSError, HTTPException, KeyError, IndexError, ValueError, TypeError) as exc:
        raise RuntimeError("Inferensi lokal tidak tersedia.") from exc


def send_one(row, call=request, sleep=time.sleep, attempts=6):
    body = payload(row)
    # Payload sama, kunci sama.
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    idem = hashlib.sha256(("2026/v1/" + canonical).encode()).hexdigest()
    trace = []
    for n in range(attempts):
        try:
            status, echo = call(
                MOCK_PORT, "/hasil", body, headers={"Idempotency-Key": idem}, timeout=4
            )
        except TRANSPORT:
            status, echo = "gangguan koneksi", None
        except ValueError:
            status, echo = "respons rusak", None
        trace.append(status)
        if status in (200, 201):
            return dict(
                kode=row["kode"],
                sukses=echo == body,
                riwayat=trace,
                keterangan="terverifikasi" if echo == body else "isi balasan berbeda",
            )
        if status not in (
            408,
            429,
            500,
            502,
            503,
            504,
            "gangguan koneksi",
            "respons rusak",
        ):
            break
        if n + 1 < attempts:
            sleep(min(2, 0.15 * 2**n) + random.uniform(0, 0.1))
    return dict(
        kode=row["kode"], sukses=False, riwayat=trace, keterangan="belum terkonfirmasi"
    )


def send_all(rows):
    result = [send_one(r) for r in rows]
    try:
        status, values = request(MOCK_PORT, "/hasil", timeout=4)
        verified = (
            status == 200
            and isinstance(values, list)
            and all(values.count(payload(r)) == 1 for r in rows)
        )
    except (OSError, HTTPException, ValueError):
        verified, values = False, None
    return dict(
        sukses=verified and all(r["sukses"] for r in result),
        terkirim=result,
        terverifikasi=verified,
        jumlah_di_api=len(values) if isinstance(values, list) else None,
    )
