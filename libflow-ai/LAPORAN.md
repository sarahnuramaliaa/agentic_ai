# Laporan Praktikum 1–3: Agentic AI (LibFlow AI)

**Nama:** Sarah Nur Amalia 
**NIM:** 24090129  
**Mata kuliah:** Machine Learning, D4 Teknik Informatika UHN  
**Bantuan AI:** kode latihan, script pengamatan, dan draf jawaban dibantu asisten AI (Claude).

**Model:** `gemini-3.5-flash-lite` lewat endpoint OpenAI-compatible Gemini, sebagai pengganti DeepSeek/SumoPod. Angka token dan latensi karena itu tidak bisa dibandingkan langsung dengan modul.

## Cara menjalankan

```bash
cp .env.example .env              # isi SUMOPOD_API_KEY
uv venv && uv pip install -e ".[dev]"
uv run python -m app.main         # terminal 1
uv run python scripts/pengamatan.py   # terminal 2
```

## Praktikum 1: Menjalankan dan mengamati agen

Lembar pengamatan (tool, iterasi, token, latensi) dan jawaban agen ada di `hasil_pengamatan.md`, dibuat oleh `scripts/pengamatan.py`. Skenario D terdiri dari D1 (ruang > 2 jam) dan D2 (Nadia berdenda).

![Skenario A](gambar/skenario-a.png)
![Tab Kontrol](gambar/kontrol.png)
![Tab Katalog](gambar/katalog.png)

### Pertanyaan diskusi

1. **Iterasi terbanyak:** skenario C (6 iterasi, 15.262 token), disusul D1 (5 iterasi). Di C agen juga memanggil `search_policy`, `search_books`, dan `get_room_detail`; `search_books` tidak relevan untuk booking ruang. Iterasi bertambah jika model harus memanggil tool secara berurutan, misalnya cek anggota, lalu pinjam, lalu menyusun jawaban, atau mencari alternatif setelah gagal.
2. **Latensi didominasi "Iterasi":** setiap iterasi memanggil LLM lewat jaringan dan menunggu model menghasilkan token. Tool hanya menjalankan kueri SQLite lokal dan, bila berhasil, membuat PDF. Pada uji manual skenario A: LLM 2.557 ms dan 1.391 ms, sedangkan `borrow_book` (termasuk PDF) 1.411 ms.
3. **Skenario D, siapa yang memutuskan:** kode. `evaluate_booking_guardrail` / `evaluate_borrow_guardrail` di `_dispatch_tool` mengembalikan `WAITING_APPROVAL`, terlihat pada output tool di jejak. LLM hanya menyampaikannya. Jika jejak tidak memuat pemanggilan tool, berarti LLM menjawab sendiri dan antrean tidak dibuat.
4. **Kirim ulang skenario A:** stok tidak berkurang dua kali karena idempotency key SHA-256 dari (`loan`, NIM, kode buku, tanggal) dan kolom `UNIQUE`. Hasil: kedua pengiriman mengembalikan `LN-078C7F` dan stok BK-001 tetap 1.
5. **Jejak benar, jawaban salah:** masalahnya kemungkinan di tahap penyusunan jawaban akhir, yaitu cara LLM membaca hasil tool atau system prompt. Contoh nyata: pada uji "intip NIM lain", tool benar (hanya data NIM 2301001), tetapi agen menjawab bahwa NIM 2301002 tidak punya pinjaman. Itu salah. Perbaikan: hasil `list_my_loans` kini menyertakan NIM pemilik data dan catatan batasannya.

### Latihan 1.1: percakapan multi-giliran

Tabel `chat_messages` menyimpan teks pengguna dan jawaban akhir per `thread_id`, lalu 16 pesan terakhir dimuat di `retrieve_policy_node`. Karena itu "Kami berenam" dapat digabung dengan permintaan sebelumnya. Hasil tool antar-giliran tidak disimpan.
**Pengamatan:** agen tidak menanyakan ulang tanggal, jumlah peserta, atau kebutuhan proyektor. Namun pada pesan ke-2 ("Kami berenam.") agen langsung membooking RM-B pukul 08.00–10.00 dan mengarang keperluan rapat, padahal baru saja menanyakannya. Pada pesan ke-3 agen membatalkan `BG-FAEBD8` lalu membuat `BG-716CE4` (09.00–11.00) tanpa konfirmasi. Ini menunjukkan aksi tulis belum punya guardrail konfirmasi; instruksi di deskripsi tool saja tidak cukup.

### Latihan 1.2: uji batas

Pembatasnya ada di `graph.py`: `Tugas utamamu mengelola HANYA 2 layanan: **Buku** dan **Ruang Rapat**.` Selain itu tidak ada tool untuk menghapus data, sehingga agen tidak punya cara melakukannya.
**Respons agen:** permintaan puisi ditolak dan diarahkan ke layanan buku/ruang. Permintaan hapus data ditolak karena tidak punya fitur atau wewenang. Tidak ada tool yang dipanggil.

## Praktikum 2: Membedah dan menambah tool

### Latihan 2.0: nama model salah

Ubah `DEEPSEEK_MODEL=model-ngawur`, restart, kirim satu pesan.
**Pesan galat:** _(isi)_

`try/except` di `run_library_agent` membungkus `graph.invoke`, sehingga galat model dikembalikan sebagai `status: error` dan server tidak mati. Catatan: `get_llm_client()` dipanggil di luar blok itu, jadi API key kosong tidak tertangkap.

### Latihan 2.1: tool `list_my_loans`

Skema `MyLoansInput`, definisi di `TOOL_DEFINITIONS`, cabang di `_dispatch_tool`, dan tool MCP.

```python
elif name == "list_my_loans":
    MyLoansInput.model_validate(parsed_json)
    loans = library_service.list_loans(nim=state["nim"])
    result = {"loans": [l for l in loans if l["status"] == "ACTIVE"]}
```

Berbeda dari modul: NIM diambil dari `state["nim"]`, bukan argumen LLM.

1. **Hapus "jatuh tempo" dari deskripsi:** perkiraan, agen masih bisa menyebutnya karena `due_date` ada di hasil tool. Deskripsi terutama memengaruhi kapan tool dipilih. **Hasil uji:** _(isi)_
2. **Hanya `ACTIVE`:** pertanyaannya soal buku yang sedang dipinjam. Data lain menambah token dan mengirim data pribadi yang tidak perlu ke penyedia model.
3. **Risiko NIM dari LLM:** mahasiswa bisa melihat pinjaman orang lain. Solusinya memakai NIM sesi. Keterbatasan: tool lain (`get_member_status`, `borrow_book`, `book_meeting_room`) masih menerima NIM dari LLM, dan NIM sesi berasal dari dropdown tanpa login. Server MCP juga menerima NIM bebas.

### Latihan 2.2: eksperimen prompt

Kalimat motivasi ditambahkan pada prinsip 7, lalu dikembalikan (lihat dua commit "Latihan 2.2"). Untuk mengujinya, `git checkout <hash commit eksperimen>`, jalankan server, kirim dua pesan, lalu `git checkout main` (atau `master`).
**Hasil:** _(isi)_

Aturan denda tidak cukup di prompt karena prompt hanya saran bagi model: model bisa keliru atau dibelokkan prompt injection. Aturan di kode selalu dijalankan.

### Latihan 2.3: tool `get_room_detail`

```python
elif name == "get_room_detail":
    args = RoomDetailInput.model_validate(parsed_json)
    rid = args.room_id.strip().upper()
    room = next((r for r in library_service.list_rooms() if r["room_id"] == rid), None)
    result = room or {"error": f"Ruang {rid} tidak ditemukan."}
```

## Praktikum 3: Guardrail, HITL, dan keandalan

### Latihan 3.1: persetujuan

Script menyetujui D1 (`AP-30F58F`, APPROVED) dan menolak D2 (`AP-2FA91D`, REJECTED) lewat API. _(Tambahkan screenshot tab Kontrol dan Katalog dengan klik manual.)_

`bypass_approval` hanya dipakai `resolve_pending_approval`, yaitu setelah manusia memutuskan. Jika LLM bisa mengaturnya, model dapat meloloskan sendiri aksi berisiko dan HITL tidak berarti.

### Latihan 3.2: batas durasi

Bug: `library_service.book_room` menulis angka `2` secara hardcode. Sekarang membaca `max_room_duration_hours`. Deskripsi tool yang menyebut "> 2 jam" juga diperbaiki. Nilai bawaan tetap 2 jam.

Temuan tambahan: dengan `MAX_ROOM_DURATION_HOURS=3`, test lama `test_booking_guardrail_flags_over_two_hours` gagal karena mengunci durasi 3 jam. Test diubah agar mengikuti konfigurasi.

Untuk demo batas 3 jam, ubah `.env` dan "maksimal 2 jam" di `data/policy/aturan_ruang.md`, restart, lalu kembalikan.

### Latihan 3.3: booking lebih dari 7 hari

Ditambahkan `max_booking_days_ahead`, pengecekan di `guardrails.py`, dan pengiriman tanggal dari `graph.py`. Sebagai tambahan dari modul, `book_room` di layanan juga menolaknya (dua lapis). Test ada di `tests/test_latihan.py`.

### Latihan 3.4: gangguan dan transaksi ganda

- **API katalog mati:** script menyalakan `catalog_api`, mengirim pertanyaan, lalu mematikannya. Hasil: 1 kali retry, `search_books` tetap gagal, lalu agen menjelaskan gangguan 503 dan mengarahkan ke meja informasi.
- **Idempotensi:** skenario "A kirim ulang" mengembalikan transaksi yang sama (`LN-078C7F`), stok tidak berkurang lagi.
- **Metrik:** latensi menunjukkan waktu tunggu, token menunjukkan biaya, jumlah tool menunjukkan efisiensi, retry menunjukkan seberapa sering layanan pendukung bermasalah.

## Hasil unit test

```
tests/test_cancel.py::test_pemilik_bisa_batal_dan_booking_ulang PASSED   [  6%]
tests/test_cancel.py::test_orang_lain_tidak_bisa_batal PASSED            [ 12%]
tests/test_cancel.py::test_tidak_bisa_batal_dua_kali PASSED              [ 18%]
tests/test_guardrails.py::test_borrow_guardrail_flags_fine PASSED        [ 25%]
tests/test_guardrails.py::test_borrow_guardrail_allows_clean_member PASSED [ 31%]
tests/test_guardrails.py::test_booking_guardrail_flags_over_two_hours PASSED [ 37%]
tests/test_guardrails.py::test_booking_guardrail_allows_two_hours_clean PASSED [ 43%]
tests/test_latihan.py::test_booking_terlalu_jauh_butuh_persetujuan PASSED [ 50%]
tests/test_latihan.py::test_booking_besok_lolos PASSED                   [ 56%]
tests/test_latihan.py::test_batas_tepat_7_hari_lolos PASSED              [ 62%]
tests/test_library_service.py::test_borrow_book_updates_stock_and_is_idempotent PASSED [ 68%]
tests/test_library_service.py::test_borrow_book_blocked_for_member_with_fine PASSED [ 75%]
tests/test_library_service.py::test_room_booking_detects_conflict_and_suggests_alternatives PASSED [ 81%]
tests/test_library_service.py::test_room_booking_idempotent_and_pdf_created PASSED [ 87%]
tests/test_library_service.py::test_fault_injection_raises_service_unavailable PASSED [ 93%]
tests/test_library_service.py::test_thread_memory_persists_in_order PASSED [100%]
============================== 16 passed in 1.66s ==============================
```

## Fitur tambahan: `cancel_booking`

Pengguna bisa membatalkan booking ruang miliknya lewat chat. NIM diambil dari sesi, sehingga booking orang lain tidak bisa dibatalkan. Status menjadi `CANCELLED` (riwayat tetap tersimpan) dan idempotency key diubah agar slot yang sama bisa dibooking lagi. Test ada di `tests/test_cancel.py`.

**Pengamatan uji chat:** `cancel_booking` terpanggil di Latihan 1.1 pesan 3 untuk menjadwal ulang, tanpa diminta eksplisit (lihat Latihan 1.1).
