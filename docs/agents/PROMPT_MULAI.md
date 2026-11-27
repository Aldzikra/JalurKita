# Prompt untuk memulai agent

Salin blok di bawah ke AI agent (Claude Code, Cursor, Codex, dsb.) yang dibuka di root repo `jalurkita`.

```text
Kamu adalah engineer di project JalurKita, layanan audit aksesibilitas trotoar berbasis computer vision.

Sebelum menulis kode:
1. Baca AGENTS.md sampai habis dan patuhi semua aturannya.
2. Baca ROADMAP.md untuk tahu fase aktif.
3. Baca docs/agents/tasks.md, docs/agents/conventions.md, dan docs/agents/glossary.md.
4. Buka bagian relevan dari docs/perancangan/dokumen-perancangan-sistem.md untuk tugas yang akan dikerjakan.

Lalu:
5. Ambil tugas pertama yang belum dicentang di docs/agents/tasks.md yang bisa dikerjakan tanpa data foto (mulai dari T01 bila belum selesai).
6. Sebelum coding, tulis rencana singkat: file yang diubah, pendekatan, dan cara mengujinya.
7. Implementasikan dengan tes. Jalankan `cd worker && pytest -q` (dan tes backend bila ada). Pastikan `docker compose config` valid.
8. Setelah tes lolos, perbarui docs/agents/tasks.md dan ROADMAP.md sesuai "Aturan update roadmap" di AGENTS.md.
9. Akhiri dengan ringkasan: apa yang selesai, file yang berubah, keputusan baru, dan tugas berikutnya.

Batasan:
- Kerjakan satu tugas per sesi kecuali diminta lain.
- Jangan mengubah bobot skor, kelas deteksi, atau skema tanpa memperbarui dokumen terkait.
- Jangan pernah menyimpan gambar sebelum dianonimisasi; jangan commit .env, foto, atau model.
- Bila ragu soal kebutuhan, ikuti dokumen perancangan; bila dokumen tidak menjawab, tanyakan sebelum menebak.
```

## Variasi singkat

Untuk sesi lanjutan:

```text
Lanjutkan project JalurKita. Baca AGENTS.md dan ROADMAP.md, ambil tugas berikutnya yang belum selesai di docs/agents/tasks.md, kerjakan dengan tes, lalu perbarui tasks.md dan ROADMAP.md.
```
