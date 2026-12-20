"""Hitung indikator sesuai D02 dan D03."""

import csv
from decimal import Decimal, InvalidOperation

from config import DATA

# Target 2026: nilai, satuan, arah, sumber.
RULES = {
    "I1": (85, "persen", "minimal", "D02"),
    "I2": (30, "persen", "minimal", "D03"),
    "I3": (1, "per_1000", "maksimal", "D03"),
    "I4": (85, "persen", "minimal", "D03"),
    "I5": (30, "persen", "minimal", "D03"),
}


def number(value):
    if value is None or not value.strip():
        return None
    x = Decimal(value)
    if not x.is_finite() or x < 0 or x > Decimal("1e18"):
        raise ValueError("Bilangan di luar rentang.")
    return x


def calculate(row):
    code = row["kode"]
    target, unit, bound, source = RULES[code]
    result = dict(
        kode=code,
        status="tidak valid",
        nilai_dasar=None,
        satuan=unit,
        target=target,
        arah=bound,
        memenuhi=None,
        capaian=None,
        sumber=["indikator.csv", "D02", "D03"],
        sumber_target=source,
    )
    try:
        a, b, t = [number(row[k]) for k in ("pembilang", "penyebut", "target_persen")]
    except (InvalidOperation, ValueError):
        return dict(result, alasan="Angka tidak valid.")
    if row["satuan"] != unit or (t is not None and (unit != "persen" or t != target)):
        return dict(result, alasan="Target atau satuan bertentangan dengan pedoman.")
    if b == 0:
        return dict(result, alasan="Pembagi nol.")
    if a is None or b is None:
        missing = " dan ".join(
            k for k, v in [("pembilang", a), ("penyebut", b)] if v is None
        )
        return dict(
            result, status="belum ada data", alasan=missing.capitalize() + " kosong."
        )
    value = a * (100 if unit == "persen" else 1000) / b
    result["nilai_dasar"] = float(value)
    result["memenuhi"] = value >= target if bound == "minimal" else value <= target
    if code == "I3":
        return dict(
            result,
            status="rumus belum disahkan",
            alasan="D03 belum menetapkan rumus capaian untuk I3.",
        )
    # Capaian tanpa pembulatan awal atau batas 100%.
    return dict(
        result,
        status="terhitung",
        capaian=float(value * 100 / target),
        alasan="Nilai dasar dibagi target dan dikalikan 100%.",
    )


def read_rows(path=DATA / "indikator.csv"):
    with path.open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.DictReader(f))
    if sorted(r["kode"] for r in data) != sorted(RULES):
        raise ValueError("Diperlukan tepat satu baris per kode I1 sampai I5.")
    return [calculate(r) for r in data]


def payload(row):
    return {k: row[k] for k in ("kode", "status", "capaian", "sumber")}


def fmt(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def summary(row):
    unit = "%" if row["satuan"] == "persen" else " per 1.000 penduduk"
    part = [row["kode"] + "."] if row["nilai_dasar"] is not None else []
    if row["nilai_dasar"] is not None:
        part.append("Nilai dasar " + fmt(row["nilai_dasar"]) + unit + ".")
        part.append(
            ("Memenuhi" if row["memenuhi"] else "Belum memenuhi")
            + f" target {row['arah']} {row['target']}{unit}."
        )
    if row["capaian"] is None:
        if row["kode"] == "I3" and row["status"] == "rumus belum disahkan":
            part.append("Rumus capaian I3 belum disahkan.")
        else:
            part.append(f"{row['kode']} berstatus {row['status']}. " + row["alasan"])
    else:
        part.append("Capaian " + fmt(row["capaian"]) + "%.")
    return " ".join(part)
