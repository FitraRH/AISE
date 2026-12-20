# Private AI Server

Prototipe AI lokal untuk asisten dokumen dan perhitungan indikator. Model Qwen2.5-1.5B-Instruct Q4_K_M dijalankan dengan llama.cpp dan FastAPI. Hybrid: 12 layer GPU, sisanya CPU, konteks 2.048 token.

## Setup dan run

Windows 11, Python 3.11+ x64 (diuji dengan 3.13.4), driver NVIDIA, ruang kosong sekitar 5 GB. Jalankan PowerShell dari folder AISE.

```powershell
.\setup.bat
.\run.bat
```

Setup pertama perlu internet untuk mengunduh model dan runtime. Buka http://127.0.0.1:8000/ dengan username `demo` dan password dari `runtime/kunci.txt`. Jangan bagikan kunci. Hentikan server dengan Ctrl+C.

## API

Di terminal kedua (server masih berjalan):

```powershell
$base = "http://127.0.0.1:8000/v1"
curl.exe -i "$base/status"
$h = @{"X-API-Key" = (Get-Content .\runtime\kunci.txt -Raw).Trim()}
Invoke-RestMethod "$base/status" -Headers $h
$q = @{pertanyaan="Berapa target air minum saat ini?"} | ConvertTo-Json
Invoke-RestMethod "$base/tanya" -Method Post -Headers $h -ContentType "application/json" -Body $q
$g = @{pertanyaan="Jelaskan manfaat privasi data."} | ConvertTo-Json
Invoke-RestMethod "$base/generasi" -Method Post -Headers $h -ContentType "application/json" -Body $g
Invoke-RestMethod "$base/indikator" -Headers $h
Invoke-RestMethod "$base/kirim" -Method Post -Headers $h -ContentType "application/json" -Body "{}"
(Invoke-RestMethod "http://127.0.0.1:8099/hasil").Count
```

Tanpa kunci: HTTP 401. `/v1/generasi` menghasilkan teks bebas, bukan jawaban berbasis dokumen. Kirim dua kali untuk mengecek bahwa jumlah data tetap 5.

## Cara kerja

- RAG ekstraktif dengan aturan dan kata kunci; D02 menggantikan D01, komentar tersembunyi D04 disaring.
- Python Decimal menghitung indikator. Data kosong, pembagi nol dan rumus belum sah ditangani terpisah.
- Retry menangani gangguan API, Idempotency-Key mencegah duplikasi.

## Uji offline

Hentikan server, putuskan internet, lalu jalankan `run.bat`. Di terminal kedua:

```powershell
.\test.bat
```

Uji RTX 3050 pada 18 Desember 2026: 48/48 pertanyaan regresi, 15/15 unit test, 12/12 penolakan akses. Lima jawaban memakai aturan setelah model menolak. Laporan lengkap ada di `hasil/`; kegagalan awal pada CPU ada di `development_results.md`. Skor bukan jaminan akurasi pertanyaan baru.

Penjelasan teknis dan pimpinan ada di `Penjelasan.pdf`. Untuk membuat ZIP pengumpulan kembali, jalankan `.\package.bat`. Jangan sertakan runtime, kunci, atau .venv.

## Keterbatasan

- Retrieval belum optimal untuk semua parafrasa (misalnya pertanyaan realisasi I1 atau apakah I5 bisa dihitung).
- Belum ada fallback CPU dan benchmark jumlah layer GPU.
- Belum diuji untuk 30 pengguna bersamaan; HTTPS dan hak akses per pengguna belum diterapkan.
- Penyimpanan API tiruan hanya selama proses hidup.

ChatGPT/Codex membantu desain, penulisan kode, pengujian dan dokumentasi. Pengujian offline RTX 3050 dijalankan pada perangkat peserta.

Referensi: [Qwen GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), [llama.cpp b13385](https://github.com/ggml-org/llama.cpp/releases/tag/b13385).
