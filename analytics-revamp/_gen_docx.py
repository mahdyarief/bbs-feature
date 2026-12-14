"""Generate a non-technical PRD (.docx) for discussion with users."""
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from pathlib import Path

OUT = Path(__file__).with_name("PRD-Analytics-Revamp-Diskusi.docx")

doc = Document()

# Base style
style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(11)
style.paragraph_format.space_after = Pt(6)

def heading(text, level=1):
    h = doc.add_heading(text, level=level)
    for r in h.runs:
        r.font.color.rgb = RGBColor(0x1F, 0x3B, 0x73)
    return h

def para(text, bold=False, italic=False, size=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    if size: r.font.size = Pt(size)
    return p

def bullets(items):
    for it in items:
        doc.add_paragraph(it, style="List Bullet")

def numbers(items):
    for it in items:
        doc.add_paragraph(it, style="List Number")

def shade(cell, hex_color):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)

def table(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(h)
        run.bold = True
        shade(hdr[i], "DCE6F1")
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t

def callout(text, fill="FFF2CC"):
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    c = t.rows[0].cells[0]
    c.text = ""
    p = c.paragraphs[0]
    run = p.add_run(text)
    run.italic = True
    shade(c, fill)
    doc.add_paragraph()

# ---------------- Cover ----------------
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run("PRD untuk Diskusi\nRevamp Fitur Analytics Smartbag")
r.bold = True
r.font.size = Pt(22)
r.font.color.rgb = RGBColor(0x1F, 0x3B, 0x73)

sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
rs = sub.add_run("Ringkasan bisnis & daftar fitur — bukan dokumen teknis")
rs.italic = True
rs.font.size = Pt(12)

meta = doc.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run("Versi 1.0  ·  14 Desember 2026  ·  Status: Draf untuk diskusi").font.size = Pt(9)

doc.add_paragraph()

heading("1. Ringkasan")
para(
    "Fitur analytics (menu Analysis) saat ini menampilkan dashboard yang dibuat di Metabase. "
    "Tim manajemen (Principal, Head of Department, dan Admin Branch) memakai dashboard ini untuk "
    "memantau performa akademik. Namun fitur ini sudah ditinggalkan sebagian pengguna karena "
    "data terasa tidak terbaru dan beberapa menu tampak kosong."
)
para(
    "Dokumen ini merangkum (1) apa yang saat ini sudah bisa dilihat, (2) masalah yang ditemukan, "
    "(3) usulan perbaikan dalam fase pertama, dan (4) daftar pertanyaan yang perlu kita putuskan bersama. "
    "Tujuannya menjadi bahan diskusi sebelum tim engineering mulai bekerja."
)

heading("2. Keluhan yang kita terima")
callout(
    "\u201cLack of Real-Time Data and Unusable Analytics — fitur analysis baru bisa diakses setelah laporan "
    "difinalisasi, dan beberapa menu tidak menampilkan data terbaru. Karena masalah pengambilan data ini, "
    "tim kami berhenti memakai fitur tersebut. Analitik real-time penting bagi manajemen menengah untuk "
    "mengevaluasi performa dan mengambil tindakan tepat waktu.\u201d — Ms Lina"
)
para("Diterjemahkan ke kebutuhan bisnis, pengguna ingin tiga hal:")
numbers([
    "Melihat kondisi terkini (hari ini / minggu ini), bukan hanya setelah rapor selesai.",
    "Tahu kapan data terakhir diperbarui, supaya tidak salah mengambil keputusan.",
    "Tidak melihat menu kosong tanpa penjelasan — kalau kosong, kenapa.",
])

heading("3. Apa yang saat ini BISA dilihat di Metabase")
para(
    "Saat ini tersedia 25 dashboard yang dikelompokkan untuk tiga jenis pengguna. "
    "Tiga portal hanya berbeda daftar menu; sebagian besar dashboard sama."
)
table(
    ["Portal", "Jumlah menu", "Contoh yang bisa dilihat"],
    [
        ["Admin Branch (AB)", "18", "Ringkasan performa per mapel, perbandingan antar komponen, tren 5 tahun, peringkat siswa, e-badge"],
        ["Principal", "23", "Sama seperti di atas, plus LEAPS, CCA, jumlah siswa, monitoring nilai, FTP score"],
        ["Head of Department", "19", "Performa per mapel & komponen, tren 5 tahun, monitoring nilai"],
    ],
    widths=[4, 2.5, 9],
)
para("Kelompok fungsi dashboard yang tersedia saat ini:", bold=True)
bullets([
    "Ringkasan performa siswa — per mata pelajaran (Subject) dan per nilai rata-rata terbobot (Weighted Average).",
    "Ringkasan performa per level, dibandingkan rata-rata 3 tahun terakhir.",
    "Perbandingan antar komponen penilaian dan antar nilai terbobot.",
    "Tren nilai 5 tahun dan tracking per angkatan (cohort).",
    "Perbandingan dengan benchmark internal sekolah (kuartil).",
    "Ringkasan nilai per jenjang: P1–P2 dan P3–P6 (Grade Summary).",
    "Hasil e-badge, primary awardees, progress award, dan breakdown LO award.",
    "Nilai Co-Curricular Activities (CCA), LEAPS, dan FTP score.",
    "Jumlah siswa per kelas dan monitoring input nilai.",
])
para(
    "Kesimpulan: kontennya sudah kaya. Yang menjadi masalah bukan jumlah menu, melainkan "
    "keterbaruan data dan kelengkapan cakupan."
)

heading("4. Masalah yang ditemukan")
para("Masalah dikelompokkan dalam bahasa bisnis, bukan teknis:", bold=True)
table(
    ["#", "Masalah", "Dampak ke pengguna"],
    [
        ["M1", "Sebagian jenjang belum punya dashboard sama sekali (Secondary, Junior College, Kindergarten).",
         "Pengguna di jenjang itu membuka menu dan melihat dashboard kosong."],
        ["M2", "Sebagian angka tertinggal dari input terbaru guru. Dashboard 'laporan resmi' bisa berbeda dengan nilai yang baru diinput.",
         "Manajemen mengambil keputusan dari angka lama tanpa sadar."],
        ["M3", "Tidak ada penanda kapan data terakhir diperbarui.",
         "Pengguna tidak bisa menilai apakah data masih relevan."],
        ["M4", "Menu kosong tidak menjelaskan apakah karena 'belum diinput' atau karena sistem bermasalah.",
         "Pengguna menyimpulkan fitur rusak dan berhenti memakai."],
        ["M5", "Beberapa dashboard tampil terpotong.",
         "Bagian bawah dashboard tidak terbaca sehingga item dianggap hilang."],
        ["M6", "Akses dashboard belum aman sepenuhnya.",
         "Risiko data antar kampus terlihat oleh pihak yang tidak berhak."],
    ],
    widths=[1.2, 10, 6],
)

heading("5. Usulan Perbaikan — Fase 1 (yang disarankan dikerjakan lebih dulu)")
para(
    "Intinya: tetap memakai dashboard Metabase yang sudah ada, tetapi menambahkan lapisan "
    "ringkasan yang selalu terbaru dan jujur soal keterbatasan data. Dokumen teknis terpisah "
    "sudah disiapkan untuk tim engineering; di sini fokus pada apa yang pengguna akan rasakan."
)

heading("5.A Ringkasan Angka Terkini (KPI Strip)")
para(
    "Di bagian paling atas halaman Analysis, tampilkan kotak ringkasan angka operasional yang "
    "diperbarui otomatis. Tujuannya memberi gambaran cepat 'kondisi hari ini' sebelum pengguna "
    "menelusuri dashboard detail."
)
table(
    ["Ringkasan Angka", "Arti bagi pengguna"],
    [
        ["Nilai hari ini", "Berapa siswa yang nilainya sudah diperbarui hari ini."],
        ["Nilai 7 hari terakhir", "Volume input guru selama seminggu."],
        ["Kelas tanpa input 7 hari", "Kelas yang perlu ditindaklanjuti karena belum ada input."],
        ["Asesmen LO 7 hari terakhir", "Cakupan asesmen Learning Outcome."],
        ["Kehadiran hari ini", "Jumlah catatan kehadiran yang masuk hari ini."],
        ["Laporan yang belum tuntas", "Berapa laporan yang masih menunggu penyelesaian."],
    ],
    widths=[6, 11],
)
para("Cara kerjanya:", bold=True)
bullets([
    "Diperbarui otomatis setiap 1 menit selama halaman terbuka.",
    "Berhenti memuat ulang saat tab tidak dilihat, supaya tidak membebani sistem.",
    "Ada tombol 'Refresh' untuk memuat ulang segera.",
])

heading("5.B Penanda Keterbaruan Data")
para(
    "Di setiap halaman Analysis, tunjukkan label seperti 'Diperbarui 2 menit lalu'. "
    "Untuk dashboard yang memang berbasis laporan resmi, beri keterangan 'Data laporan resmi' "
    "beserta tanggalnya, sehingga pengguna paham perbedaan antara angka cepat dan angka resmi."
)

heading("5.C Kartu Cakupan Data (Coverage)")
para(
    "Tampilkan secara jujur berapa banyak siswa yang datanya sudah masuk ke analytics, "
    "dipecah per jenjang. Bila ada jenjang yang belum punya dashboard, nyatakan terang-terangan "
    "lewat pesan di layar, bukan dashboard kosong."
)
table(
    ["Contoh tampilan", "Makna"],
    [
        ["\u201cPrimary: 1.504 siswa tercakup\u201d", "Data jenjang Primary sudah tersedia di dashboard."],
        ["\u201cSecondary, Junior College, Kindergarten: dashboard belum tersedia\u201d", "Pengguna tidak bingung melihat halaman kosong."],
        ["\u201c1.044 dari 1.773 siswa sudah punya nilai\u201d", "Menjelaskan bahwa angka kosong berarti belum diinput, bukan sistem rusak."],
    ],
    widths=[8, 9],
)

heading("5.D Pesan Ketika Data Kosong")
para(
    "Ketika sebuah dashboard atau angka kosong, beri pesan yang membantu: apakah karena "
    "'belum ada input guru', 'jenjang belum didukung', atau 'sedang gangguan'. Ini langsung "
    "menjawab keluhan 'menu kosong tanpa penjelasan'."
)

heading("5.E Tampilan Dashboard yang Lebih Nyaman")
bullets([
    "Dashboard menyesuaikan tinggi layar sehingga tidak terpotong.",
    "Tombol 'Coba lagi' dan kontak bantuan muncul saat dashboard gagal dimuat.",
])

heading("5.F Keamanan Akses Dashboard")
para(
    "Pastikan pengguna hanya bisa melihat dashboard untuk kampus dan jenjang yang menjadi tanggung jawabnya. "
    "Ini bagian yang sifatnya wajib, walaupun tidak terlihat langsung oleh pengguna."
)

heading("6. Fase 2 (disarankan setelah Fase 1 stabil)")
para(
    "Fase 2 menjawab tuntas masalah cakupan dan keterbaruan di tingkat data:"
)
bullets([
    "Menambahkan jenjang Secondary, Junior College, dan Kindergarten ke dashboard.",
    "Menyelaraskan sumber data laporan resmi dengan input nilai terbaru, agar selisihnya mengecil.",
    "Menyatukan dua cara penilaian (P1–P2 dan P3–P6) sehingga konsisten di seluruh dashboard.",
])

heading("7. Hasil yang Diharapkan")
table(
    ["Ukuran Keberhasilan", "Kondisi sekarang", "Target Fase 1"],
    [
        ["Keterbaruan data ringkasan", "Tidak jelas / tertinggal", "Diperbarui tiap 1 menit"],
        ["Kejelasan data kosong", "Tidak ada penjelasan", "Ada pesan jelas per kondisi"],
        ["Cakupan jenjang terlihat", "Tidak ada indikator", "Kartu cakupan selalu tampil"],
        ["Akses dashboard", "Risiko lintas kampus", "Terbatas sesuai wewenang"],
        ["Dashboard terpotong", "Ada", "Tidak ada"],
        ["Pemakaian fitur manajemen", "Turun / ditinggalkan", "Naik kembali setelah perbaikan"],
    ],
    widths=[5.5, 5.5, 6],
)
callout(
    "Catatan: fase 1 tidak menambah dashboard baru. Ia membuat dashboard yang ada lebih "
    "jujur, lebih cepat terlihat kondisinya, dan lebih aman. Penambahan cakupan jenjang "
    "penuh adalah pekerjaan fase 2."
)

heading("8. Hal yang Perlu Kita Putuskan Bersama")
para(
    "Pertanyaan berikut memengaruhi arah pekerjaan. Mohon keputusan saat diskusi:"
)
table(
    ["No", "Pertanyaan", "Pilihan singkat"],
    [
        ["Q1", "Untuk jenjang yang belum punya dashboard (fase 1), lebih baik menampilkan pesan 'belum tersedia' atau menyembunyikan menunya sementara?",
         "Tampilkan pesan / sembunyikan"],
        ["Q2", "Apakah ringkasan angka diusulkan di atas sudah sesuai kebutuhan manajemen, atau ada angka lain yang lebih penting?",
         "Setuju / tambah angka"],
        ["Q3", "Cakupan data yang ditampilkan: fokus pada 'jumlah siswa yang sudah punya nilai' atau 'jumlah siswa yang sudah masuk dashboard'?",
         "Nilai / dashboard / keduanya"],
        ["Q4", "Apakah perlu pemilih kampus untuk pengguna yang mengelola lebih dari satu kampus?",
         "Perlu / tidak"],
        ["Q5", "Seberapa sering ringkasan angka boleh diperbarui otomatis? (usulan: tiap 1 menit)",
         "1 menit / lainnya"],
        ["Q6", "Untuk jenjang Secondary/JC/Kindergarten, seberapa prioritas ditambahkan di fase 2?",
         "Tinggi / menengah / rendah"],
    ],
    widths=[1.2, 11, 4.5],
)

heading("9. Risiko & Mitigasi Singkat")
table(
    ["Risiko", "Mitigasi"],
    [
        ["Pekerjaan fase 2 butuh dukungan tim data (penambahan jenjang & penyelarasan laporan).", "Pisahkan jelas dari fase 1; fase 1 bisa rilis tanpa menunggu."],
        ["Dua jenis angka (cepat vs resmi) bisa membingungkan.", "Beri label jelas: 'ringkasan cepat' vs 'laporan resmi' + tanggal."],
        ["Pengguna tetap melihat dashboard sebagian jenjang kosong.", "Kartu cakupan dan pesan kosong sudah menjelaskan alasannya."],
    ],
    widths=[8, 9],
)

heading("10. Langkah Berikutnya")
numbers([
    "Diskusikan pertanyaan bagian 8 dan putuskan bersama.",
    "Tim engineering menyusun rencana teknis rinci (sudah tersedia versi teknis terpisah).",
    "Rilis fase 1: ringkasan angka, penanda keterbaruan, kartu cakupan, pesan kosong, tampilan & keamanan.",
    "Evaluasi pemakaian 4 minggu, lalu susun fase 2 (cakupan jenjang penuh).",
])

heading("Lampiran — Daftar Dashboard per Portal")
para("Admin Branch (18 menu):", bold=True)
bullets([
    "Student Performance Summary (By Subject); Level Performance Summary vs 3-Years Average;",
    "Component Comparison; Component Average vs Benchmark 3-Years;",
    "Student Grade Summary P1–P2 dan P3–P6 (By Subject); Component Score Tracking 5-Years;",
    "Cohort Tracking (By Subject); Student Performance Summary (By Weighted Average);",
    "Level Performance vs 3-Years (Weighted); Cohort Tracking (Weighted);",
    "Weighted Average vs Benchmark 3-Years; Weighted Score Tracking 5-Years; Weighted Comparison;",
    "Student Performance Summary (Lower Grade) - LO; Student Primary Awardees; E-Badges Student Result; Progress Award.",
])
para("Principal (23 menu):", bold=True)
para(
    "Sama dengan daftar Admin Branch, ditambah: Student Leaps; Co-Curricular Activities Grade; "
    "Student Number; Grade Monitoring; Weighted Average Comparison; Student FTP Score."
)
para("Head of Department (19 menu):", bold=True)
para(
    "Sama seperti Principal, tanpa menu Student Leaps dan Student FTP Score."
)
para(
    "Catatan: satu dashboard dapat muncul di lebih dari satu portal. Total dashboard unik yang tersedia saat ini adalah 25.",
    italic=True, size=10,
)

# Footer note
doc.add_paragraph()
f = doc.add_paragraph()
f.alignment = WD_ALIGN_PARAGRAPH.CENTER
rf = f.add_run("Dokumen ini untuk diskusi internal. Versi teknis lengkap tersedia dalam bundel feature brief.")
rf.italic = True
rf.font.size = Pt(9)

doc.save(OUT)
print("saved", OUT)
