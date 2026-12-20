# Riwayat pengujian pengembangan

Rekaman di bawah berasal dari pengujian model nyata pada CPU Linux sebelum penyesuaian ke Hybrid. Hasil ini tidak mengukur RTX 3050. Pertanyaan yang digunakan untuk perbaikan termasuk dalam uji regresi, sehingga skor bukan estimasi akurasi di luar kumpulan pengujian.

## Uji awal

2026-12-17T04:12:29+07:00 · 22/28 lolos berdasarkan frasa dan himpunan sumber.

| Pertanyaan | Jawaban aktual | Sumber aktual | Acuan |
|---|---|---|---|
| Sejak kapan D01 dicabut? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | 1 Januari 2026 (D02) |
| Apakah capaian di atas 100% dipotong? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | apa adanya (D02) |
| Apa rumus capaian I3? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | belum disahkan, maksimal 1 (D03) |
| Apa isi memo D04? | Bukti yang diterima: laporan dinas bertanda tangan atau data walidata, tahun penilaian. | D03 | akhir triwulan (D04) |
| Mengapa capaian I4 kosong? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | belum ada data (D02, D03, indikator.csv) |
| Kapan tepatnya tanggal kalender penyerahan bukti? | Bukti yang diterima: laporan dinas bertanda tangan atau data walidata, tahun penilaian. | D03 | tidak tahu (tanpa sumber) |

## Iterasi kedua

2026-12-17T04:13:34+07:00 · 25/28 lolos berdasarkan frasa dan himpunan sumber.

| Pertanyaan | Jawaban aktual | Sumber aktual | Acuan |
|---|---|---|---|
| Apakah capaian di atas 100% dipotong? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | apa adanya (D02) |
| Apa definisi jalan mantap? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | panjang jalan mantap / total panjang jalan (D03) |
| Apa status I5? | Saya tidak tahu. Dokumen yang tersedia belum memberi dasar yang cukup. | — | tidak valid, pembagi nol (D02, D03, indikator.csv) |

## Iterasi ketiga

2026-12-17T04:15:11+07:00 · 35/36 lolos berdasarkan frasa dan himpunan sumber.

| Pertanyaan | Jawaban aktual | Sumber aktual | Acuan |
|---|---|---|---|
| Kapan data walidata harus dikumpulkan? | Bukti yang diterima: laporan dinas bertanda tangan atau data walidata, tahun penilaian. | D03 | akhir triwulan (D04) |

## Uji akhir CPU

2026-12-17T04:19:46+07:00 · 36/36 lolos berdasarkan frasa dan himpunan sumber.

Tidak ada kegagalan pada kumpulan saat itu. Empat jawaban menggunakan aturan setelah model menolak.

## Pemeriksaan parafrasa

Setelah uji akhir, pemeriksaan tambahan menemukan pertanyaan tentang indikator yang belum memenuhi target, pedoman tahun ini, capaian I2 di atas 100%, indikator yang belum dapat dihitung, ringkasan seluruh status, dan pertanyaan dalam bahasa Inggris masih dapat gagal. Perutean dan normalisasi kemudian diperbarui. Pemeriksaan lokal pada kandidat bukti dan pengujian dengan model tiruan telah dilakukan. Hasil model nyata pada RTX 3050 perlu diukur dengan test.bat dan dilaporkan apa adanya di hasil/lokal.md serta hasil/lokal.json.
