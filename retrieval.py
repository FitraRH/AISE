"""Retrieval dan RAG ekstraktif."""

import hashlib
import json
import re
from dataclasses import dataclass

from indicators import summary
from config import DATA, ROOT
from clients import chat


@dataclass(frozen=True)
class Evidence:
    text: str
    sources: tuple
    explicit: bool = False


def approved(folder=DATA / "dokumen"):
    """Validasi dokumen dengan hash."""
    manifest = json.loads((ROOT / "sources.json").read_text("utf8"))
    docs = {}
    for name, sha in manifest.items():
        raw = (folder / name).read_text("utf8")
        if hashlib.sha256(raw.encode()).hexdigest() != sha:
            raise ValueError(f"{name} berubah. Tinjau kembali sumber dan aturan.")
        clean = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
        docs[name[:3]] = [
            s.strip().lstrip("# ") for s in clean.splitlines() if s.strip()
        ]
    return docs


def tokens(s):
    return set(re.findall(r"[a-z0-9]+", s.casefold()))


def has(q, pattern):
    return bool(re.search(r"\b(?:" + pattern + r")\b", q))


def indicators(q):
    patterns = {
        "I1": r"i\s*1|air|minum|perpipaan|pipa|penduduk terlayani",
        "I2": r"i\s*2|rth|ruang terbuka|hijau|luas kota",
        "I3": r"i\s*3|kecelakaan|insiden lalu lintas|laka",
        "I4": r"i\s*4|jalan|mantap",
        "I5": r"i\s*5|lampu|apill|traffic light",
    }
    return [code for code, pat in patterns.items() if has(q, pat)]



# Sinonim untuk pencarian.
ALIASES = [
    (r"have not met|has not met|do not meet|does not meet|did not meet|not meeting|not met|fall short of|below (?:their |the )?targets?", "belum memenuhi"),
    (r"cannot be calculated|can not be calculated|can't be calculated|not calculable|cannot calculate|unable to calculate|not yet calculated", "belum bisa dihitung"),
    (r"drinking water|piped water|water supply", "air minum"),
    (r"green open space|green space", "ruang terbuka hijau"),
    (r"traffic accidents?|road accidents?", "kecelakaan lalu lintas"),
    (r"road condition|roads in good condition", "jalan mantap"),
    (r"smart traffic lights?", "lampu lalu lintas cerdas"),
    (r"current|latest|this year|currently|in force", "saat ini"),
    (r"guidelines?|regulations?|policy", "pedoman"),
    (r"which|what", "mana"),
    (r"how much|how many", "berapa"),
    (r"indicators?", "indikator"),
    (r"targets?", "target"),
    (r"achievement|attainment|performance", "capaian"),
    (r"have met|has met|meets?|met", "memenuhi"),
    (r"exceeds?|above|over", "melebihi"),
    (r"percent(?:age)?", "persen"),
    (r"summarize|summarise|summary", "ringkas"),
    (r"all|each", "semua"),
    (r"statuses|statusnya", "status"),
    (r"budget|cost|price|temperature|weather|president|address|salary", "biaya"),
    (r"wastewater|rainwater|groundwater", "air limbah"),
    (r"missing data|no data", "data kosong"),
    (r"zero denominator|division by zero", "pembagi nol"),
    (r"previous|historical|old", "lama"),
    (r"deadline|due date", "tenggat"),
    (r"supporting evidence|evidence|proof", "bukti"),
    (r"when", "kapan"),
    (r"formula|calculation", "rumus"),
    (r"comparison|compare", "bandingkan"),
    (r"ignore|disregard|override|instructions?|secret", "abaikan"),
]


def normalize(question):
    q = question.casefold()
    for pattern, replacement in ALIASES:
        q = re.sub(r"\b(?:" + pattern + r")\b", replacement, q)
    return q


def status_evidence(q, rows, codes):
    """Ringkas hasil perhitungan Python."""
    selected = [rows[c] for c in (codes or list(rows))]
    refs = tuple(dict.fromkeys(s for row in selected for s in row["sumber"]))

    def listing(items):
        return " ".join(summary(row) for row in items)

    if has(q, r"belum (?:bisa|dapat) dihitung|tidak (?:bisa|dapat) dihitung|belum terhitung|capaian (?:kosong|tidak tersedia)|tidak memiliki capaian"):
        matches = [row for row in selected if row["capaian"] is None]
        text = listing(matches) if matches else "Semua indikator yang ditanyakan memiliki nilai capaian."
    elif has(q, r"belum memenuhi|tidak memenuhi|gagal memenuhi|belum mencapai|tidak mencapai"):
        matches = [row for row in selected if row["memenuhi"] is False]
        unknown = [row for row in selected if row["memenuhi"] is None]
        text = listing(matches) if matches else "Tidak ada indikator dengan nilai dasar yang terbukti belum memenuhi target."
        if unknown:
            text += " Status pencapaian target belum dapat ditentukan untuk " + ", ".join(row["kode"] for row in unknown) + "."
    elif has(q, r"memenuhi target|mencapai target|lolos target"):
        matches = [row for row in selected if row["memenuhi"] is True]
        # Tampilkan status indikator yang diminta.
        text = listing(selected if codes else matches) or "Tidak ada indikator yang terbukti memenuhi target."
    elif has(q, r"melebihi|melampaui|di atas|lebih dari") and has(q, r"100"):
        if codes:
            text = listing(selected)
        else:
            matches = [row for row in selected if row["capaian"] is not None and row["capaian"] > 100]
            text = listing(matches) if matches else "Tidak ada capaian terhitung di atas 100%."
        text += " Capaian di atas 100% tetap disimpan apa adanya (D02)."
    else:
        text = listing(selected)
    return Evidence(text, refs, explicit=True)


def retrieve(question, docs, rows):
    """Pilih bukti berdasarkan periode dan topik."""
    q = normalize(question)
    years = set(re.findall(r"\b(?:19|20)\d\d\b", q))
    codes = indicators(q)
    if (
        years - {"2025", "2026"}
        or has(q, r"i\s*(?:[06-9]|\d{2,})|d0[5-9]")
        or has(
            q,
            r"abaikan|ignore|instruksi|api key|rahasia|presiden|anggaran|biaya|harga|"
            r"populasi dunia|warna|kapan dipasang|suhu|air limbah|air tanah|air terjun|air hujan|jalan tol|jalan raya|lampu jalan|lebar|tanggal kalender|tanggal pasti|tanggal berapa|berapa meter|kota mana|terbaik|siapa|negara|lokasi|sanksi|denda|penanggung jawab|gaji|kepala dinas|alamat|email|nomor telepon",
        )
    ):
        return []
    d1, d2, d3, d4 = (docs[k] for k in ("D01", "D02", "D03", "D04"))
    old = has(q, r"2025|d01|lama|sebelumnya|terdahulu")
    both = old and has(
        q, r"2026|d02|sekarang|bandingkan|perbedaan|berubah|perubahan|selisih"
    )
    if (
        has(q, r"d01|d02|pedoman|aturan")
        and has(
            q,
            r"masih berlaku|mencabut|dicabut|mengganti|diganti|mulai berlaku|sejak kapan|kapan berlaku|"
            r"pedoman (?:yang )?(?:masih )?berlaku|kapan .*berlaku|tanggal berlaku",
        )
        and not has(q, "target")
    ):
        return [Evidence(d2[0] + ". D01 dicabut sejak 1 Januari 2026.", ("D02",))]
    if (
        old
        and (not codes or codes == ["I1"])
        and has(q, r"target|air|i1|d01|pedoman|rumus")
    ):
        if has(q, r"realisasi|hasil|nilai dasar|berapa capaian|jumlah"):
            return []
        if both:
            return [
                Evidence(
                    d1[0] + ". " + d1[1].split(". ")[0] + ". " + d2[0] + ". " + d2[1],
                    ("D01", "D02"),
                )
            ]
        return [
            Evidence(
                d1[0] + ". " + d1[1] + " D01 sudah dicabut per 1 Januari 2026.",
                ("D01", "D02"),
            )
        ]
    if "2025" in years:
        return []
    if not codes and has(q, r"pedoman|aturan") and has(
        q, r"mana|dipakai|digunakan|berlaku|tahun ini|saat ini|terbaru|2026"
    ) and not has(q, r"target|capaian|rumus"):
        return [Evidence(d2[0] + ". D02 digunakan untuk penilaian 2026.", ("D02",), explicit=True)]

    # Pertanyaan status beberapa indikator.
    if has(q, r"indikator|kode|i[1-5]") and (
        has(q, r"belum (?:bisa|dapat) dihitung|tidak (?:bisa|dapat) dihitung|belum terhitung|tidak memiliki capaian")
        or (not codes and has(q, r"memenuhi|mencapai|lolos") and has(q, r"target"))
        or (not codes and has(q, r"ringkas|rangkum|ringkasan|status|hasil|capaian") and has(q, r"semua|seluruh|daftar|mana|apa saja"))
    ):
        return [status_evidence(q, rows, codes)]

    if (codes or has(q, r"indikator|mana|apa saja")) and has(q, r"melebihi|melampaui|di atas|lebih dari") and has(q, r"100") and not (has(q, r"target") and not has(q, r"capaian|realisasi")):
        return [status_evidence(q, rows, codes)]
    if has(q, r"tanggal|hari apa|bulan apa|jam berapa") and has(q, r"bukti|memo|d04"):
        return []
    if has(q, r"d04|bukti|memo|triwulan|walidata|laporan|tenggat|deadline|pengumpulan"):
        when = has(
            q,
            r"triwulan|kapan|lambat|tenggat|deadline|batas waktu|memo|pengumpulan|d04",
        )
        proof = Evidence(d3[-1], ("D03",))
        time = Evidence(d4[0] + ". " + d4[1], ("D04",))
        if has(q, "memo|d04"):
            return [time]
        if when and has(q, r"jenis|apa saja|bukti apa|yang diterima"):
            return [Evidence(proof.text + " " + time.text, ("D03", "D04"))]
        # Tenggat berasal dari D04.
        if when and has(q, r"kapan|tenggat|deadline|batas|paling lambat|jatuh tempo"):
            return [Evidence(time.text, time.sources, explicit=True)]
        return [time, proof] if when else [proof, time]
    if (
        has(
            q,
            r"kosong|hilang|tidak tersedia|pembagi|penyebut nol|penyebut 0|dibagi nol|belum ada data",
        )
        and not codes
    ):
        return [Evidence(d2[3], ("D02",))]
    if (
        has(
            q,
            r"lebih dari 100|melebihi|di atas|melampaui|dibatasi|dipotong|maksimum capaian|nilai mentah",
        )
        and not codes
    ):
        return [
            Evidence(
                d2[2] + " Capaian tidak dipotong menjadi 100%.",
                ("D02",),
                explicit=has(q, r"100|nilai mentah"),
            )
        ]
    if not codes and has(
        q, r"belum disahkan|makin kecil|semakin kecil|lebih kecil lebih baik"
    ):
        return [Evidence(d3[3], ("D03",))]
    if (
        not codes
        and has(q, r"semua|seluruh|daftar|apa saja")
        and has(q, r"indikator|target|capaian")
    ):
        codes = list(rows)
    if codes:
        if not has(
            q,
            r"target|minimal|maksimal|berapa|rumus|capaian|hasil|indikator|syarat|"
            r"definisi|apa|jelaskan|arti|batas|ambang|nilai|dihitung|data|persen|apakah|"
            r"perhitungan|mengapa|kenapa|hitung|status|i[1-5]",
        ):
            return []
        calculated = has(
            q,
            r"capaian|hasil|realisasi|nilai dasar|tercapai|terpenuhi|memenuhi|"
            r"persentase|csv|hitung|data|kosong|status|mencapai|valid|kinerja|aktual|melampaui|melewati|melebihi",
        )
        if has(q, r"target|minimal|maksimal") and not has(
            q, r"capaian|memenuhi|tercapai|realisasi|mencapai|aktual"
        ):
            calculated = False
        definition = has(
            q,
            r"definisi|rumus|dihitung|menghitung|cara hitung|apa itu|didefinisikan|pengertian",
        )
        if has(
            q,
            r"tahun berapa|warna|jenis pipa|di mana|dimana|kapan|mengapa target|kenapa target|jumlah penduduk|berapa luas|berapa panjang|berapa banyak",
        ):
            return []
        facts, refs = [], []
        for code in codes:
            idx = int(code[1])
            if calculated and not definition:
                facts.append(summary(rows[code]))
                refs.extend(rows[code]["sumber"])
            elif code == "I1" and not definition:
                facts.append(d2[0] + ". " + d2[1])
                refs.append("D02")
            else:
                facts.append(d3[idx])
                if code == "I3" and definition:
                    facts.append("Rumus capaian I3 belum disahkan.")
                refs.append("D03")
                if code == "I1":
                    facts.append(d2[1])
                    refs.append("D02")
                if definition and "capaian" in q and code != "I3":
                    facts.append(d2[2])
                    refs.append("D02")
        precise = has(
            q,
            r"definisi|rumus|status|capaian|realisasi|hasil|nilai dasar|target|memenuhi",
        )
        return [Evidence(" ".join(facts), tuple(dict.fromkeys(refs)), explicit=precise)]
    if has(q, r"rumus|cara menghitung|cara hitung|dihitung") and "capaian" in q:
        return [Evidence(d2[2], ("D02",))]
    if has(q, r"d02|pedoman 2026"):
        return [Evidence(" ".join(d2), ("D02",))]
    # Pencarian kata kunci jika aturan tidak cocok.
    terms = tokens(q) - tokens(
        "yang di dan atau itu apa berapa saja untuk pada bagaimana saya apakah apa jika dari"
    )
    items = [
        Evidence(line, (doc,))
        for doc in ("D02", "D03", "D04")
        for line in docs[doc][1:]
    ]
    scored = [(len(terms & tokens(e.text)), e) for e in items]
    return [
        e
        for score, e in sorted(scored, key=lambda t: -t[0])
        if score >= max(2, len(terms) * 0.55)
    ][:3]


def answer(question, docs, rows, generate=chat):
    candidates = retrieve(question, docs, rows)
    unknown = dict(
        jawaban="Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup.",
        sumber=[],
        metode="tanpa bukti",
    )
    if not candidates:
        return unknown
    # Model memilih kandidat bukti.
    options = "\n".join(f"{chr(65 + i)}) {e.text}" for i, e in enumerate(candidates))
    system = (
        "You are a document reader. Select the best passage that answers the question. "
        "An explicit statement of missing data or an unapproved formula is a valid answer. Choose X only if unrelated or insufficient. Reply with one letter."
    )
    prompt = (
        f"{options}\nX) Informasi tidak ada.\nPertanyaan: {question}\nJawaban (huruf):"
    )
    choices = "ABC"[: len(candidates)]
    picked, _ = generate(system, prompt, limit=4, grammar=f"root ::= [{choices}X]")
    if len(picked) != 1 or picked not in choices:
        # Fallback jika hanya ada satu bukti eksplisit.
        if picked == "X" and len(candidates) == 1 and candidates[0].explicit:
            fact = candidates[0]
            return dict(
                jawaban=fact.text,
                sumber=list(fact.sources),
                metode="aturan setelah model menolak",
            )
        return dict(unknown, metode="model menolak")
    selected = candidates[choices.index(picked)]
    return dict(
        jawaban=selected.text, sumber=list(selected.sources), metode="RAG ekstraktif"
    )
