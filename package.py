"""Kemas file pengumpulan."""

from zipfile import ZIP_DEFLATED, ZipFile

from config import ROOT

ALLOW = [
    "README.md",
    "development_results.md",
    "Penjelasan.pdf",
    "requirements.txt",
    ".gitignore",
    "sources.json",
    "demo.html",
    "setup.py",
    "main.py",
    "indicators.py",
    "retrieval.py",
    "clients.py",
    "config.py",
    "evaluate.py",
    "package.py",
    "test_system.py",
    "setup.bat",
    "run.bat",
    "test.bat",
    "package.bat",
    "data/indikator.csv",
    "data/api_tiruan.py",
    "data/dokumen/D01_pedoman_2025.md",
    "data/dokumen/D02_pedoman_2026.md",
    "data/dokumen/D03_definisi.md",
    "data/dokumen/D04_memo.md",
]


def package(dest):
    names = ALLOW.copy()
    names.extend(name for name in ("hasil/unit.txt", "hasil/lokal.md", "hasil/lokal.json") if (ROOT / name).is_file())
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as z:
        for name in names:
            z.write(ROOT / name, "AISE/" + name)
    with ZipFile(dest) as z:
        if z.testzip() is not None:
            raise RuntimeError("ZIP rusak.")
    print("Paket selesai:", dest)


if __name__ == "__main__":
    package(ROOT / "AISE_Pengumpulan.zip")
