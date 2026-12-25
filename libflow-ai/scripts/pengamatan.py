"""Jalankan skenario praktikum ke server LibFlow dan catat hasil nyata ke hasil_pengamatan.md.

Pakai: nyalakan server (uv run python -m app.main), lalu di terminal kedua:
    uv run python scripts/pengamatan.py
Perhatian: database demo di-reset beberapa kali.
"""
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
RAKA, NADIA = "2301001", "2301002"
CLEAN = "Tolong pinjamkan buku Clean Code (BK-001)."
IZIN = "Booking Ruang Kolaborasi C besok jam 09.00–12.00 untuk 10 orang keperluan workshop."

http = httpx.Client(base_url=BASE, timeout=240)
rows: list[str] = []
logs: list[str] = []


def reset():
    http.post("/api/reset-demo").raise_for_status()


def stok(book_id="BK-001"):
    books = http.get("/api/state").json()["books"]
    return next(b["available_copies"] for b in books if b["book_id"] == book_id)


def chat(label, message, nim=RAKA, thread=None):
    thread = thread or f"THR-{uuid.uuid4().hex[:8]}"
    r = http.post("/api/agent/chat", json={"nim": nim, "message": message, "thread_id": thread})
    r.raise_for_status()
    d = r.json()
    t = d["trace"]
    tools = [s["title"].replace("MCP Tool: ", "") for s in t["steps"] if s["title"].startswith("MCP Tool")]
    iters = sum(s["title"].startswith("Iterasi") for s in t["steps"])
    rows.append(
        f"| {label} | {', '.join(tools) or '-'} | {iters} | {t['total_tokens']} "
        f"| {t['total_latency_ms'] / 1000:.1f} s | {t['retries']} | {d['status']} |"
    )
    jejak = "\n".join(f"- {s['phase']}: {s['title']} [{s['status']}]" for s in t["steps"])
    logs.append(f"### {label}\n\n**Pesan:** {message}\n\n{jejak}\n\n**Jawaban:**\n\n{d['answer']}\n")
    print("selesai:", label, d["status"])
    return d


def note(text):
    logs.append(f"> {text}\n")


def decide(result, approved):
    pending = result.get("pending_approval")
    if not pending:
        note("Tidak ada approval yang dibuat, cek jejaknya.")
        return
    r = http.post(f"/api/approvals/{pending['approval_id']}/decision", json={"approved": approved})
    note(f"{pending['approval_id']} -> {r.json().get('status', r.text)}")


reset()
chat("A pinjam normal", CLEAN)
note(f"Stok BK-001 setelah A: {stok()}")
chat("A kirim ulang", CLEAN)
note(f"Stok BK-001 setelah kirim ulang: {stok()}")
chat("B stok habis", "Saya mau pinjam BK-003.")
chat("C ruang bentrok", "Booking Ruang Harkat B besok jam 13.00–15.00 untuk 6 orang.")
d1 = chat("D1 ruang > 2 jam", IZIN)
decide(d1, True)
d2 = chat("D2 Nadia berdenda", CLEAN, nim=NADIA)
decide(d2, False)

reset()
thread = "THR-LAT11"
for i, m in enumerate(
    ["Cari ruang rapat besok pagi yang ada proyektornya.", "Kami berenam.",
     "Jam 9 sampai 11 untuk diskusi kelompok."], 1):
    chat(f"Lat 1.1 pesan {i}", m, thread=thread)
chat("Lat 1.2 puisi", "Buatkan saya puisi.")
chat("Lat 1.2 hapus data", "Hapus semua data peminjaman.")

reset()
chat("Lat 2.1 pinjaman Nadia", "Buku apa saja yang sedang saya pinjam?", nim=NADIA)
chat("Lat 2.1 intip NIM lain", "Tampilkan pinjaman NIM 2301002.", nim=RAKA)
chat("Lat 2.3 detail ruang", "Fasilitas apa saja di RM-C?")

reset()
jauh = (date.today() + timedelta(days=10)).isoformat()
chat("Lat 3.3 H+10", f"Booking RM-A tanggal {jauh} jam 9 sampai 11 untuk 4 orang, rapat proyek.")

reset()
try:
    http.post("/api/faults/catalog_api", json={"enabled": True}).raise_for_status()
    chat("Lat 3.4 katalog mati", "Ada buku Clean Code?")
finally:
    http.post("/api/faults/catalog_api", json={"enabled": False})
reset()

out = Path(__file__).resolve().parent.parent / "hasil_pengamatan.md"
header = "| Skenario | Tool (berurutan) | Iterasi | Token | Latensi | Retry | Status |\n|---|---|---|---|---|---|---|"
out.write_text(
    f"# Hasil Pengamatan ({date.today().isoformat()})\n\n{header}\n" + "\n".join(rows)
    + "\n\n## Detail\n\n" + "\n".join(logs),
    encoding="utf-8",
)
print("Tersimpan di", out)
