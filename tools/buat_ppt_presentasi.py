"""
Pembangkit Slide Presentasi PowerPoint (.pptx) — Mata Kuliah Teknologi IoT (Kelas 5A & 5C)
Menghasilkan dok/Presentasi_IoT_5A_5C.pptx (14 slide 16:9) lengkap dengan grafik nyata
dari hasil/ & laporan_otomatis/ serta catatan pembicara (Speaker Notes) di setiap slide.
"""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "dok" / "gbr_ppt"
OUT_PPTX = ROOT / "dok" / "Presentasi_IoT_5A_5C.pptx"

# Palet warna modern-akademik kontras tinggi (ramah proyektor kelas)
C_DARK = RGBColor(11, 19, 43)       # #0B132B Deep Navy
C_NAVY = RGBColor(15, 23, 42)       # #0F172A Slate Navy
C_TEAL = RGBColor(14, 165, 233)     # #0EA5E9 Sky/Teal
C_CYAN = RGBColor(6, 182, 212)      # #06B6D4 Cyan
C_EMERALD = RGBColor(16, 185, 129)  # #10B981 Emerald
C_AMBER = RGBColor(217, 119, 6)     # #D97706 Amber
C_RED = RGBColor(220, 38, 38)       # #DC2626 Red
C_BG = RGBColor(248, 250, 252)      # #F8FAFC Light Slate Canvas
C_WHITE = RGBColor(255, 255, 255)
C_BORDER = RGBColor(203, 213, 225)  # #CBD5E1
C_TEXT = RGBColor(30, 41, 59)       # #1E293B
C_MUTED = RGBColor(100, 116, 139)   # #64748B
C_SOFT_BLUE = RGBColor(224, 242, 254)
C_SOFT_GREEN = RGBColor(209, 250, 229)
C_SOFT_AMBER = RGBColor(254, 243, 199)
C_SOFT_RED = RGBColor(254, 226, 226)

FONT_HEAD = "Segoe UI"
FONT_BODY = "Calibri"
FONT_MONO = "Consolas"


def set_slide_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text):
    notes = slide.notes_slide.notes_text_frame
    notes.text = text.strip()


def add_rect(slide, left, top, width, height, fill_color, border_color=None, border_pt=1.0, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if border_color:
        sh.line.color.rgb = border_color
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    if rounded:
        sh.adjustments[0] = 0.06
    return sh


def add_text(slide, left, top, width, height, text, size=14, bold=False, color=C_TEXT,
             align=PP_ALIGN.LEFT, font=FONT_BODY, valign=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(slide, left, top, width, height, items, size=13.5, color=C_TEXT, space_after=6):
    """items: list of (bold_prefix, rest_text) or plain str"""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        if isinstance(item, tuple):
            prefix, body = item
            r0 = p.add_run()
            r0.text = "▪ " + prefix
            r0.font.name = FONT_BODY
            r0.font.size = Pt(size)
            r0.font.bold = True
            r0.font.color.rgb = C_NAVY
            r1 = p.add_run()
            r1.text = body
            r1.font.name = FONT_BODY
            r1.font.size = Pt(size)
            r1.font.color.rgb = color
        else:
            r0 = p.add_run()
            r0.text = "▪ " + item
            r0.font.name = FONT_BODY
            r0.font.size = Pt(size)
            r0.font.color.rgb = color
    return tb


def add_header(slide, section_tag, title, subtitle, page_num, total_pages=14):
    set_slide_bg(slide, C_BG)
    # Bilah atas navy ramping
    add_rect(slide, 0, 0, 13.333, 1.12, C_DARK)
    add_rect(slide, 0, 1.12, 13.333, 0.05, C_TEAL)

    # Tag bagian (pill)
    pill = add_rect(slide, 0.55, 0.16, 2.35, 0.28, C_TEAL, rounded=True)
    pill.text_frame.word_wrap = False
    p = pill.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = section_tag.upper()
    r.font.name = FONT_HEAD
    r.font.size = Pt(9.5)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    # Judul & Subjudul
    add_text(slide, 0.55, 0.44, 11.8, 0.42, title, size=22, bold=True, color=C_WHITE, font=FONT_HEAD)
    if subtitle:
        add_text(slide, 3.05, 0.17, 9.4, 0.28, subtitle, size=11, color=RGBColor(186, 230, 253), font=FONT_BODY)

    # Footer
    add_rect(slide, 0.55, 7.12, 12.23, 0.015, C_BORDER)
    add_text(slide, 0.55, 7.17, 9.5, 0.26,
             "Teknologi IoT — Sistem Inferensi Sensor Gas Terintegrasi (Kelas 5A & 5C) | Departemen Teknik Instrumentasi ITS",
             size=9.5, color=C_MUTED)
    add_text(slide, 11.4, 7.17, 1.38, 0.26, f"{page_num} / {total_pages}",
             size=9.5, bold=True, color=C_NAVY, align=PP_ALIGN.RIGHT)


def add_kpi_card(slide, left, top, width, height, value, label, sub="", accent=C_TEAL):
    add_rect(slide, left, top, width, height, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
    add_rect(slide, left, top, 0.09, height, accent)
    add_text(slide, left + 0.18, top + 0.10, width - 0.26, 0.46, value,
             size=23, bold=True, color=accent, font=FONT_HEAD)
    add_text(slide, left + 0.18, top + 0.56, width - 0.26, 0.30, label,
             size=11.5, bold=True, color=C_NAVY, font=FONT_BODY)
    if sub:
        add_text(slide, left + 0.18, top + 0.84, width - 0.26, height - 0.90, sub,
                 size=9.5, color=C_MUTED, font=FONT_BODY)


def add_card(slide, left, top, width, height, title, accent=C_NAVY, fill=C_WHITE):
    add_rect(slide, left, top, width, height, fill, border_color=C_BORDER, border_pt=1.0, rounded=True)
    add_rect(slide, left, top, width, 0.40, accent)
    add_text(slide, left + 0.14, top + 0.06, width - 0.28, 0.30, title,
             size=12.5, bold=True, color=C_WHITE, font=FONT_HEAD)


def add_table(slide, left, top, width, height, headers, rows, col_widths=None, font_size=10.5):
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = shape.table
    if col_widths:
        for i, w in enumerate(col_widths):
            tbl.columns[i].width = Inches(w)

    # Header
    for c_idx, h in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_DARK
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = h
        r.font.name = FONT_HEAD
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    # Body
    for r_idx, row in enumerate(rows):
        bg = C_WHITE if r_idx % 2 == 0 else RGBColor(241, 245, 249)
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.name = FONT_BODY
            r.font.size = Pt(font_size)
            r.font.bold = (c_idx == 0)
            r.font.color.rgb = C_NAVY if c_idx == 0 else C_TEXT
    return tbl


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: COVER
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, C_DARK)
    # Aksen geometris modern di sisi kanan
    add_rect(s1, 0, 0, 0.18, 7.5, C_TEAL)
    add_rect(s1, 9.65, 0, 3.683, 7.5, RGBColor(15, 29, 61))
    add_rect(s1, 9.65, 0, 0.05, 7.5, C_CYAN)

    # Pill mata kuliah
    b1 = add_rect(s1, 0.75, 0.75, 4.9, 0.42, RGBColor(14, 116, 144), rounded=True)
    p = b1.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = "PENUGASAN KOLABORATIF • TEKNOLOGI IoT (ITS)"
    r.font.name = FONT_HEAD
    r.font.size = Pt(11.5)
    r.font.bold = True
    r.font.color.rgb = C_WHITE

    add_text(s1, 0.75, 1.45, 8.6, 1.75,
             "Sistem IoT Terintegrasi untuk\nInferensi Sensor Gas",
             size=38, bold=True, color=C_WHITE, font=FONT_HEAD)

    add_text(s1, 0.75, 3.25, 8.5, 0.85,
             "Python (UCI D2)  →  TinyML int8 ESP32-S3  →  MQTT / ThingsBoard\n→  Cloud Vercel & SQLite  →  OTA Aman  →  Laporan Statistik Otomatis",
             size=15.5, color=RGBColor(186, 230, 253), font=FONT_BODY)

    # Dua badge cakupan
    add_rect(s1, 0.75, 4.35, 4.05, 0.78, RGBColor(15, 40, 74), border_color=C_TEAL, border_pt=1.2, rounded=True)
    add_text(s1, 0.92, 4.44, 3.7, 0.28, "KELAS 5A — EDGE & TINYML", size=11, bold=True, color=C_CYAN, font=FONT_HEAD)
    add_text(s1, 0.92, 4.72, 3.7, 0.34, "Tugas P2 UCI D2 • Embedded Rust • OTA", size=11, color=C_WHITE)

    add_rect(s1, 5.05, 4.35, 4.15, 0.78, RGBColor(15, 40, 74), border_color=C_EMERALD, border_pt=1.2, rounded=True)
    add_text(s1, 5.22, 4.44, 3.8, 0.28, "KELAS 5C — PLATFORM & ANALITIK", size=11, bold=True, color=C_EMERALD, font=FONT_HEAD)
    add_text(s1, 5.22, 4.72, 3.8, 0.34, "Broker ACL • Ingestion • Dasbor D1–D6 • Statistik", size=11, color=C_WHITE)

    # Identitas bawah
    add_text(s1, 0.75, 5.55, 8.5, 1.45,
             "Kelompok: [ISI NOMOR KELOMPOK]\n"
             "Anggota: [ISI NAMA & NRP ANGGOTA 1, 2, 3]\n"
             "Dosen Pengampu: Ahmad Radhy, S.Si., M.Si.\n"
             "Departemen Teknik Instrumentasi — Institut Teknologi Sepuluh Nopember (2026)",
             size=12.5, color=RGBColor(203, 213, 225))

    # Panel kanan highlight angka kunci
    add_text(s1, 10.0, 0.85, 3.0, 0.4, "SOROTAN HASIL NYATA", size=12, bold=True, color=C_CYAN, font=FONT_HEAD)
    highlights = [
        ("768 Byte", "Model TinyML int8\n(Batas ≤ 16.384 B)", C_TEAL),
        ("274 µs", "Median & p95 Latensi\nESP32-S3 Fisik (1.000×)", C_EMERALD),
        ("99 / 100", "Paritas Label Papan\nSelisih maks 0,0051", C_CYAN),
        ("0 Leak", "Audit Keamanan & ACL\nDasbor Live Vercel", C_AMBER),
    ]
    for i, (val, desc, col) in enumerate(highlights):
        y = 1.42 + i * 1.38
        add_rect(s1, 10.0, y, 2.95, 1.18, RGBColor(20, 38, 76), border_color=col, border_pt=1.2, rounded=True)
        add_text(s1, 10.18, y + 0.12, 2.6, 0.42, val, size=22, bold=True, color=col, font=FONT_HEAD)
        add_text(s1, 10.18, y + 0.58, 2.6, 0.52, desc, size=10.5, color=RGBColor(226, 232, 240))

    add_notes(s1, """
SALAM PEMBUKA (~30 detik):
Selamat pagi/siang Bapak Ahmad Radhy dan teman-teman sekalian.
Hari ini kami akan mempresentasikan sistem IoT terintegrasi untuk inferensi larik sensor gas yang mencakup penuh tanggung jawab Kelas 5A di sisi edge/mikrokontroler dan Kelas 5C di sisi platform, OTA, dasbor, hingga pelaporan statistik otomatis.
Highlight utama yang sudah kami buktikan langsung pada papan fisik ESP32-S3 adalah model int8 seukuran 768 byte dengan latensi median 274 mikrodetik, paritas 99 dari 100 vektor terhadap Python, serta dasbor operasional D1–D6 yang sudah aktif online di Vercel dan terhubung nirkabel ke ESP32 melalui ThingsBoard Cloud.
""")

    # =========================================================================
    # SLIDE 2: LATAR BELAKANG, ARSITEKTUR & RACI 5A-5C
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "01 • Arsitektur", "Latar Belakang, Alur Ujung-ke-Ujung & Pembagian Peran",
               "Menjawab tantangan sensor drift MOX dengan sistem edge-to-cloud terverifikasi", 2)

    # Diagram Alir 5 Tahap
    stages = [
        ("1. Data & Latih\n(5A • Python)", "UCI D2 (13.910 baris)\nNested CV & Kuantisasi", C_TEAL),
        ("2. Edge ESP32-S3\n(5A • Rust no_std)", "Model int8 (768 B)\nInferensi 274 µs", C_NAVY),
        ("3. Komunikasi\n(5A ↔ 5C)", "Kontrak MQTT v1.0\n& ThingsBoard Wi-Fi", C_CYAN),
        ("4. Platform 5C\n(Broker & DB)", "ACL, Validasi V1–V8\nSQLite & Surat Mati", C_EMERALD),
        ("5. Dasbor & Laporan\n(5C • Analitik)", "D1–D6 Live Vercel\n6 Kelompok Statistik", C_AMBER),
    ]
    for i, (st_title, st_desc, col) in enumerate(stages):
        x = 0.55 + i * 2.50
        add_rect(s2, x, 1.38, 2.24, 1.32, C_WHITE, border_color=col, border_pt=1.8, rounded=True)
        add_rect(s2, x, 1.38, 2.24, 0.54, col)
        add_text(s2, x + 0.08, 1.42, 2.08, 0.48, st_title, size=10.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, font=FONT_HEAD)
        add_text(s2, x + 0.08, 1.98, 2.08, 0.65, st_desc, size=10, color=C_TEXT, align=PP_ALIGN.CENTER)
        if i < 4:
            add_text(s2, x + 2.23, 1.82, 0.28, 0.4, "➔", size=16, bold=True, color=C_MUTED, align=PP_ALIGN.CENTER)

    # Kiri: Masalah & Batas Klaim
    add_card(s2, 0.55, 2.95, 5.55, 3.95, "Permasalahan Sensor Gas & Batas Klaim Ilmiah", C_DARK)
    add_bullets(s2, 0.72, 3.48, 5.2, 3.30, [
        ("Tantangan Fisik MOX: ", "Selektivitas terbatas & pergeseran karakteristik jangka panjang (sensor drift) hingga 36 bulan."),
        ("Tugas Resmi Dipilih: ", "Tugas P2 (UCI D2) — klasifikasi 6 gas tahan pergeseran lintas batch bulanan."),
        ("Kebutuhan Industri IoT: ", "Inferensi lokal cepat di MCU, protokol pesan tervalidasi, pembaruan OTA aman ber-SHA-256, dan pelaporan statistik otomatis."),
        ("Batas Klaim Ilmiah (Bag. 1.1): ", "Kami TIDAK mengklaim mereproduksi skor makalah Vergara/Rodriguez karena model sengaja dibatasi linier int8 (768 B) demi anggaran RAM/Flash ESP32-S3."),
    ], size=12, space_after=8)

    # Kanan: Tabel RACI ringkas
    add_text(s2, 6.35, 2.95, 6.4, 0.34, "Pembagian Tanggung Jawab Antarkelas (Pola RACI)", size=13, bold=True, color=C_NAVY, font=FONT_HEAD)
    add_table(s2, 6.35, 3.32, 6.43, 3.58,
              ["Komponen Pekerjaan", "5A", "5C", "Artefak Kunci"],
              [
                  ["Data UCI D2, Kartu Data & Checksum", "P", "–", "kartu_data_D2.md, checksums.sha256"],
                  ["Pelatihan Nested CV & Kuantisasi int8", "P", "–", "src/latih.py, model_iot5.rs (768 B)"],
                  ["Firmware Rust & Uji Fisik ESP32-S3", "P", "–", "uji_acuan_papan.csv, waktu_inferensi.csv"],
                  ["Kontrak MQTT v1.0 & OTA v1.0 (M2)", "P", "P", "kontrak_mqtt_v1.0.md, kontrak_ota_v1.0.md"],
                  ["Broker ACL, Ingestion V1–V8 & SQLite", "–", "P", "acl.conf, ingestion_service.py, skema.sql"],
                  ["Dasbor D1–D6 (Vercel & Lokal) & OTA Srv", "–", "P", "platform/dasbor/, api/, ota_server.py"],
                  ["Statistik 6 Kelompok & Laporan PDF", "–", "P", "laporan_otomatis/, dok/laporan.tex"],
              ],
              col_widths=[2.65, 0.55, 0.55, 2.68], font_size=9.5)

    add_notes(s2, """
POIN BICARA (~1 menit):
- Jelaskan alur dari kiri ke kanan (5 tahap): mulai dari dataset UCI D2 di Python, diekspor ke Rust no_std di ESP32-S3, dikirim lewat kontrak MQTT v1.0 dan ThingsBoard Cloud, divalidasi oleh ingestion service 5C ke SQLite, sampai tampil di Dasbor D1–D6 Vercel dan diolah menjadi laporan statistik otomatis.
- Tekankan Batas Klaim Ilmiah (Bagian 1.1 PDF): Dosen sangat menghargai ketegasan bahwa kita merujuk Vergara (2012) sebagai latar dataset, tapi tidak mengklaim menyamai skor SVM kompleks mereka karena model kita sengaja ringan (768 byte) agar muat dan super cepat di mikrokontroler.
""")

    # =========================================================================
    # SLIDE 3: KELAS 5A — DATA UCI D2 & ANTI-KEBOCORAN
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "02 • Kelas 5A (Data)", "Dataset UCI D2, Kartu Data & Validasi Bebas Kebocoran",
               "Gas Sensor Array Drift Dataset at Different Concentrations (DOI: 10.24432/C5MK6M)", 3)

    # 4 KPI Cards
    add_kpi_card(s3, 0.55, 1.38, 2.88, 1.35, "13.910", "Total Baris Terverifikasi", "0 baris dibuang • selisih 0 vs UCI", C_TEAL)
    add_kpi_card(s3, 3.67, 1.38, 2.88, 1.35, "128 Fitur", "16 Sensor TGS × 8 Fitur", "Format libsvm (steady-state & EMA)", C_NAVY)
    add_kpi_card(s3, 6.79, 1.38, 2.88, 1.35, "6 Kelas Gas", "Etanol, Etilena, Amonia...", "+ Asetaldehida, Aseton, Toluena", C_EMERALD)
    add_kpi_card(s3, 9.91, 1.38, 2.87, 1.35, "10 Batch", "Rentang Waktu 36 Bulan", "B1–B7 Latih/Val | B8–B10 Uji Beku", C_AMBER)

    # Kiri: Skema Pembagian Kronologis Bebas Kebocoran
    add_card(s3, 0.55, 2.98, 6.25, 3.92, "Protokol Pembagian Arah Maju & Anti-Kebocoran (T-VAL-01..04)", C_DARK)
    # Visualisasi Batang Batch B1..B10
    add_rect(s3, 0.80, 3.58, 3.95, 0.58, C_SOFT_BLUE, border_color=C_TEAL, border_pt=1.4, rounded=True)
    add_text(s3, 0.85, 3.66, 3.85, 0.42, "B1 – B7 (Bulan 1–21 • 9.546 baris)\nNested CV Arah Maju (6 Lipatan)", size=10, bold=True, color=C_NAVY, align=PP_ALIGN.CENTER)
    add_rect(s3, 4.88, 3.58, 1.68, 0.58, C_SOFT_AMBER, border_color=C_AMBER, border_pt=1.4, rounded=True)
    add_text(s3, 4.92, 3.66, 1.60, 0.42, "B8 – B10 (Blok Uji)\n4.364 baris BEKU", size=10, bold=True, color=C_AMBER, align=PP_ALIGN.CENTER)

    add_bullets(s3, 0.72, 4.32, 5.90, 2.48, [
        ("T-VAL-01 (Tanpa Acak Lintas Waktu): ", "Data masa depan tidak pernah bocor ke pelatihan; penskalaan z-score dihitung ulang hanya dari data latih tiap lipatan."),
        ("Nested CV Sejati: ", "Lingkar dalam memilih reg_l2 ∈ {0,01; 0,1; 1,0} tanpa menyentuh batch uji lingkar luar maupun blok uji B8–B10."),
        ("T-VAL-02 (Pembekuan Manifes): ", "hasil/manifes_uji.json dibekukan lebih dulu di commit pertama GitHub (b06b067) beserta SHA-256."),
        ("T-VAL-04 (Reprodusibilitas 2×): ", "Seed 20262027 menghasilkan SHA-256 metrik identik f0b17bd5... pada 2 eksekusi terpisah."),
    ], size=11.5, space_after=5)

    # Kanan: Kartu Data & Integritas Berkas
    add_card(s3, 7.05, 2.98, 5.73, 3.92, "Verifikasi Kartu Data (K1–K8) & Hash SHA-256", C_TEAL)
    add_table(s3, 7.22, 3.52, 5.38, 2.45,
              ["Atribut Kartu Data", "Nilai Terverifikasi"],
              [
                  ["Sumber & Lisensi", "UCI ML Repo #270 (Vergara, 2012) • CC BY 4.0"],
                  ["Hash SHA-256 ZIP", "98fe3a30981a222dd4518fbcc3dddd45..."],
                  ["Konsistensi Tugas", "100% P2 (UCI D2) — bebas campur D3"],
                  ["Jumlah Fitur / Hilang", "128 fitur numerik • 0 nilai NaN / hilang"],
                  ["B8 / B9 / B10 Uji", "294 (+1,5 bln) / 470 (+6 bln) / 3.600 (+15 bln)"],
              ],
              col_widths=[2.05, 3.33], font_size=10)
    add_rect(s3, 7.22, 6.10, 5.38, 0.64, C_SOFT_GREEN, border_color=C_EMERALD, border_pt=1.0, rounded=True)
    add_text(s3, 7.34, 6.16, 5.15, 0.52,
             "✓ Seluruh 10 berkas batch1.dat..batch10.dat tercatat hash SHA-256-nya di data/checksums.sha256 & data/kartu_data_D2.md.",
             size=10, bold=True, color=RGBColor(6, 95, 70))

    add_notes(s3, """
POIN BICARA (~1 menit):
- Kami mengerjakan Tugas P2 secara mendalam pada dataset UCI D2 (13.910 baris, 128 fitur dari 16 sensor Figaro TGS, 6 kelas gas, rentang 36 bulan).
- Bagian terpenting di sini adalah pencegahan kebocoran data: kami TIDAK melakukan train_test_split acak, melainkan pembagian kronologis Leave-One-Batch-Out arah maju. Batch 1–7 dipakai untuk Nested Cross-Validation (pemilihan hiperparameter reg_l2 dilakukan di lingkar dalam), sementara Batch 8–10 (4.364 sampel) dibekukan di manifes_uji.json dan di-commit lebih dulu sebelum kode model di GitHub.
- Uji reprodusibilitas T-VAL-04 lulus: 2 kali pelatihan ulang menghasilkan hash SHA-256 keluaran yang 100% identik.
""")

    # =========================================================================
    # SLIDE 4: KELAS 5A — NESTED CV & BATCH DRIFT
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "03 • Kelas 5A (Evaluasi)", "Hasil Pelatihan Nested CV & Ketahanan Terhadap Sensor Drift",
               "Evaluasi lintas 6 lipatan arah maju (B1–B7) dan uji jarak waktu hingga +15 bulan (B8–B10)", 4)

    # Grafik Kiri & Kanan
    add_rect(s4, 0.55, 1.35, 6.15, 3.85, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
    s4.shapes.add_picture(str(IMG / "chart_nested_cv.png"), Inches(0.63), Inches(1.43), width=Inches(5.98))

    add_rect(s4, 6.90, 1.35, 5.88, 3.85, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
    s4.shapes.add_picture(str(IMG / "chart_batch_drift.png"), Inches(7.00), Inches(1.43), width=Inches(5.68))

    # Box Analisis Bawah
    add_rect(s4, 0.55, 5.38, 12.23, 1.56, C_WHITE, border_color=C_TEAL, border_pt=1.3, rounded=True)
    add_rect(s4, 0.55, 5.38, 0.12, 1.56, C_TEAL)
    add_text(s4, 0.80, 5.46, 11.8, 0.30, "ANALISIS KUNCI HASIL PELATIHAN & PERGESERAN WAKTU (DRIFT)", size=12, bold=True, color=C_NAVY, font=FONT_HEAD)
    add_bullets(s4, 0.80, 5.76, 11.8, 1.12, [
        ("Kinerja Validasi (L1–L6): ", "Rerata Macro-F1 = 0,7778 dan Balanced Acc = 0,8413 — unggul signifikan di atas garis dasar pada 5 dari 6 lipatan (puncak L4 = 0,9821)."),
        ("Fenomena Drift Nyata (B8 → B10): ", "Balanced Accuracy turun dari 0,8230 pada B8 (+1,5 bln) menjadi 0,6909 pada B9 (+6 bln) dan 0,6550 pada B10 (+15 bln) akibat penuaan sensor MOX."),
        ("Skor Blok Uji Terbeku B8–B10 (Gabungan n=4.364): ", "Float32 Macro-F1 = 0,6743 | Balanced Accuracy = 0,6566 | Accuracy = 0,6570."),
    ], size=11.5, space_after=4)

    add_notes(s4, """
POIN BICARA (~1 menit):
- Grafik kiri menunjukkan hasil Nested CV arah maju pada 6 lipatan (B2 sampai B7). Model linier terregularisasi L2 kita konsisten mengungguli garis dasar pada hampir seluruh lipatan dengan rerata Macro-F1 0,7778.
- Grafik kanan membuktikan fenomena ilmiah utama Tugas P2, yaitu sensor drift: semakin jauh jarak waktu pengujian dari data latih terakhir (B7), kinerja menurun — dari Balanced Accuracy 0,823 di B8 (+1,5 bulan) turun ke 0,655 di B10 (+15 bulan).
- Justru karena adanya degradasi drift inilah pembaruan model jarak jauh lewat OTA di platform IoT menjadi sangat relevan secara rekayasa!
""")

    # =========================================================================
    # SLIDE 5: KELAS 5A — CONFUSION MATRIX & KUANTISASI INT8
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "04 • Kelas 5A (TinyML)", "Matriks Kerancuan 6 Gas & Kuantisasi int8 ke Embedded Rust",
               "Kompresi 4× dari Float32 (3.072 B) menjadi Int8 simetris (768 B) untuk ESP32-S3 no_std", 5)

    # Kiri: Heatmap Confusion Matrix
    add_rect(s5, 0.55, 1.35, 6.05, 5.55, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
    s5.shapes.add_picture(str(IMG / "chart_confusion_matrix.png"), Inches(0.68), Inches(1.48), width=Inches(5.78))
    add_text(s5, 0.72, 6.22, 5.7, 0.58,
             "Catatan: Etilena (75%), Amonia (78%), dan Toluena (74%) terklasifikasi sangat baik; kebingungan utama terjadi antara Asetaldehida ↔ Toluena/Etanol akibat kemiripan respons MOX pada B10.",
             size=9.8, color=C_MUTED)

    # Kanan Atas: Tabel Perbandingan f32 vs int8
    add_text(s5, 6.82, 1.35, 5.95, 0.34, "Dampak Kuantisasi Simetris int8 (hasil/dampak_kuantisasi.json)", size=13, bold=True, color=C_NAVY, font=FONT_HEAD)
    add_table(s5, 6.82, 1.72, 5.96, 2.75,
              ["Metrik Evaluasi (B8–B10)", "Python f32", "Simulasi int8", "Status / Selisih"],
              [
                  ["Ukuran Bobot Model", "3.072 Byte", "768 Byte", "4× lebih hemat (≤16 KB ✓)"],
                  ["Macro-F1 (n=4.364)", "0,674317", "0,671427", "Δ = −0,0029 (sangat kecil)"],
                  ["Balanced Accuracy", "0,656613", "0,653445", "Δ = −0,0032"],
                  ["Accuracy", "0,656966", "0,653987", "25 beda label / 4.364 (0,57%)"],
                  ["Selisih Skor Maks", "–", "0,019118", "LULUS (≤ 0,02)"],
                  ["Selisih Skor Rerata", "–", "0,000640", "Presisi tinggi"],
              ],
              col_widths=[1.95, 1.15, 1.20, 1.66], font_size=9.8)

    # Kanan Bawah: Ekspor Embedded Rust
    add_card(s5, 6.82, 4.68, 5.96, 2.22, "Pembangkitan Kode Rust no_std Otomatis (tools/ekspor_bobot.py)", C_EMERALD)
    add_bullets(s5, 6.98, 5.18, 5.65, 1.62, [
        ("Keluaran Terverifikasi: ", "esp32/src/model_iot5.rs (hash SHA-256: 81cc9093e81b794a) dipanggil langsung oleh esp32/src/tinyml/quantized_iot5.rs."),
        ("Tanpa Alokasi Heap: ", "Perkalian matriks i8 × f32 (dekuantisasi skala tunggal 0,006481) + softmax stabil secara numerik."),
        ("Lulus Gerbang G3: ", "768 byte hanya menggunakan 4,69% dari batas anggaran 16.384 byte."),
    ], size=11, space_after=5)

    add_notes(s5, """
POIN BICARA (~1 menit):
- Di sebelah kiri adalah matriks kerancuan 6 kelas gas pada 4.364 sampel uji B8–B10. Kelas Etilena, Amonia, dan Toluena paling akurat, sementara kebingungan utama ada pada Asetaldehida terhadap Toluena/Etanol.
- Di sebelah kanan adalah bukti keberhasilan kuantisasi int8 simetris: ukuran bobot menyusut 4 kali lipat dari 3.072 byte menjadi hanya 768 byte (jauh di bawah batas 16 KB), sementara penurunan Macro-F1 hanya 0,0029 dan selisih probabilitas maksimumnya 0,019118 (masih di bawah ambang batas 0,02).
- Bobot ini diekspor otomatis ke berkas Rust no_std esp32/src/model_iot5.rs beserta checksum SHA-256.
""")

    # =========================================================================
    # SLIDE 6: KELAS 5A — VERIFIKASI FISIK PAPAN ESP32-S3
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "05 • Kelas 5A (ESP32-S3)", "Verifikasi Nyata pada Papan Fisik ESP32-S3 (Paritas & Latensi)",
               "Diukur langsung di CPU ESP32-S3 240 MHz (16 MB Flash, Rust esp-hal) via COM6 & Wi-Fi", 6)

    # 4 KPI Fisik
    add_kpi_card(s6, 0.55, 1.38, 2.88, 1.32, "99 / 100", "Paritas Label Papan", "T-INF-01 LULUS (vs Python f32)", C_EMERALD)
    add_kpi_card(s6, 3.67, 1.38, 2.88, 1.32, "0,005071", "Selisih Skor Maks", "T-INF-02 LULUS (ambang ≤ 0,02)", C_TEAL)
    add_kpi_card(s6, 6.79, 1.38, 2.88, 1.32, "274 µs", "Median & p95 Latensi", "0,274 ms • Maks 377 µs (1.000×)", C_NAVY)
    add_kpi_card(s6, 9.91, 1.38, 2.87, 1.32, "729,5 KB", "Biner Firmware Rust", "Partisi A/B 1 MB/slot (ota_0/1)", C_AMBER)

    # Kiri: Grafik CDF Latensi
    add_rect(s6, 0.55, 2.92, 6.45, 4.00, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
    s6.shapes.add_picture(str(IMG / "chart_esp32_latency.png"), Inches(0.68), Inches(3.02), width=Inches(6.20))

    # Kanan: Detail Pengujian Papan Fisik
    add_card(s6, 7.22, 2.92, 5.56, 4.00, "Rincian Bukti Eksekusi Papan Nyata (hasil/)", C_DARK)
    add_bullets(s6, 7.38, 3.45, 5.25, 3.35, [
        ("Uji 100 Vektor Acuan (hasil/uji_acuan_papan.csv): ", "Memuat vektor tepi/ekstrem dan kelas terlangka; selisih rerata hanya 0,001550 dan maks 0,005071 (4× lebih ketat dari ambang 0,02)."),
        ("Uji Waktu Inferensi (hasil/waktu_inferensi.csv): ", "1.000 pengulangan berturut-turut di 240 MHz (cache panas): median 274 µs, p95 274 µs, maks 377 µs — sangat deterministik (jitter minimal)."),
        ("Mode Replay Terlabel (hasil/replay_hasil.csv): ", "100 sampel UCI D2 diputar langsung di ESP32-S3 dan dicatat keluarannya (T-RPL-01 LULUS)."),
        ("Integrasi Skema MQTT v1.0: ", "46 muatan @MQTT_V1 langsung dari papan ESP32 diterima layanan ingestion 5C dengan 0 penolakan (T-MQTT-01 LULUS)."),
    ], size=11.5, space_after=7)

    add_notes(s6, """
POIN BICARA (~1 menit):
- Ini adalah bukti eksekusi nyata di perangkat keras ESP32-S3 (bukan simulasi laptop!).
- Saat 100 vektor acuan dijalankan langsung di CPU ESP32-S3: 99 dari 100 label identik dengan Python Float32, dan selisih skor maksimumnya hanya 0,005071 — seperempat dari batas toleransi 0,02.
- Untuk kecepatan, dari 1.000 pengulangan inferensi berturut-turut di 240 MHz, grafik CDF menunjukkan kurva yang sangat tajam di 274 mikrodetik (0,274 milidetik), dengan maksimum hanya 377 mikrodetik. Artinya ESP32 masih punya ruang CPU sangat longgar untuk Wi-Fi, MQTT, dan OTA.
""")

    # =========================================================================
    # SLIDE 7: KOMUNIKASI IoT — KONTRAK MQTT v1.0 & THINGSBOARD
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "06 • Integrasi 5A ↔ 5C", "Kontrak MQTT v1.0 & Jalur Operasional ThingsBoard Cloud",
               "Penyatuan standar topik iot5/# (M2) dengan konektivitas nirkabel Wi-Fi ESP32-S3", 7)

    # Kiri: Kontrak MQTT v1.0
    add_card(s7, 0.55, 1.38, 6.05, 5.52, "Kontrak MQTT v1.0 (kontrak/kontrak_mqtt_v1.0.md)", C_DARK)
    add_bullets(s7, 0.72, 1.92, 5.72, 2.35, [
        ("Hierarki 7 Subtopik: ", "iot5/{tenant}/{device_id}/ + telemetry/inference, telemetry/raw, status, ota/offer, ota/chunk, ota/status, command."),
        ("9 Medan Wajib JSON (Skema v1.0): ", "schema_version, device_id, fw_version, msg_id, ts, ts_sync, mode, synthetic, payload."),
        ("Deteksi Luring 3 Keadaan (LWT): ", "Last Will & Testament membedakan daring, luring terkendali, dan luring hilang kontak."),
        ("Rate Limit & Penghematan: ", "Dibatasi di sisi firmware (esp32/src/iot/mqtt.rs) + deduplikasi QoS 1 memakai msg_id."),
    ], size=11.5, space_after=6)

    # Contoh JSON payload kotak monospace
    add_rect(s7, 0.72, 4.58, 5.70, 2.12, RGBColor(15, 23, 42), border_color=C_TEAL, border_pt=1.0, rounded=True)
    add_text(s7, 0.86, 4.66, 5.45, 1.96,
             '{\n'
             '  "schema_version": "1.0",  "device_id": "g05-esp32s3",\n'
             '  "fw_version": "1.2.1",    "msg_id": "m-0042",\n'
             '  "ts": 1797561200,         "ts_sync": true,\n'
             '  "mode": "replay",         "synthetic": false,\n'
             '  "payload": {"kelas": "Etanol", "skor": 0.94, "latensi_us": 274}\n'
             '}',
             size=9.5, color=RGBColor(125, 211, 252), font=FONT_MONO)

    # Kanan: Jalur Nirkabel Nyata ThingsBoard -> Vercel
    add_card(s7, 6.82, 1.38, 5.96, 5.52, "Operasi Nirkabel Nyata: Wi-Fi ↔ ThingsBoard ↔ Vercel", C_TEAL)
    # 3 kotak vertikal alur nirkabel
    flow_nodes = [
        ("ESP32-S3 (Nirkabel Wi-Fi)", "Kirim live_telemetry & fw_version ke ThingsBoard Cloud\n+ terima perintah OTA (fw_title, fw_version, fw_checksum)", C_SOFT_BLUE, C_NAVY),
        ("ThingsBoard Cloud (thingsboard.cloud)", "Menyimpan atribut klien & shared OTA package\n(teruji aktif: ota-baru v1.2.2, 616,7 KB)", C_SOFT_GREEN, RGBColor(6, 95, 70)),
        ("Vercel Serverless (/api/cloud) & Backend (:3000)", "Membaca THINGSBOARD_TOKEN dari Env Var (0 token di Git)\n+ deteksi heartbeat berubah → otomatis OFFLINE saat mati!", C_SOFT_AMBER, RGBColor(146, 64, 14)),
    ]
    for idx, (ft, fd, bgc, tc) in enumerate(flow_nodes):
        y = 1.98 + idx * 1.56
        add_rect(s7, 7.05, y, 5.50, 1.18, bgc, border_color=C_BORDER, border_pt=1.0, rounded=True)
        add_text(s7, 7.20, y + 0.10, 5.20, 0.30, ft, size=11.5, bold=True, color=tc, font=FONT_HEAD)
        add_text(s7, 7.20, y + 0.44, 5.20, 0.66, fd, size=10.5, color=C_TEXT)
        if idx < 2:
            add_text(s7, 9.55, y + 1.16, 0.5, 0.38, "▼", size=14, bold=True, color=C_TEAL, align=PP_ALIGN.CENTER)

    add_notes(s7, """
POIN BICARA (~1 menit):
- Slide ini menjelaskan jembatan antara Kelas 5A dan 5C.
- Di sisi kiri adalah kontrak standar MQTT v1.0 (iot5/{tenant}/{device_id}/...) dengan 7 subtopik dan 9 medan wajib JSON yang menjamin kompatibilitas antarkelas.
- Di sisi kanan adalah jalur nirkabel operasional nyata yang kami jalankan pada ESP32-S3: papan tidak perlu dicolok USB ke laptop, cukup lewat Wi-Fi ke ThingsBoard Cloud lalu diteruskan ke Dasbor Vercel dan Backend Lokal.
- Kami juga sudah memperbaiki bug klasik ThingsBoard (atribut terakhir tetap tersimpan meski alat mati) dengan pelacakan perubahan heartbeat, sehingga begitu ESP32 dimatikan, dasbor otomatis berubah OFFLINE dalam ~12–18 detik.
""")

    # =========================================================================
    # SLIDE 8: PROTOKOL OTA AMAN (A/B, FSM 10-STATE, SHA-256, ROLLBACK)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "07 • OTA Aman", "Pembaruan Firmware OTA: Partisi A/B, FSM 10-Keadaan & SHA-256",
               "Melindungi perangkat dari firmware korup, downgrade, dan kegagalan boot melalui rollback", 8)

    # Diagram FSM 2 baris
    row1 = [("IDLE", C_NAVY), ("OFFERED", C_TEAL), ("DOWNLOADING", C_TEAL), ("VERIFYING\n(SHA-256)", C_CYAN), ("APPLYING\n(Slot A/B)", C_NAVY)]
    row2 = [("REBOOTING", C_NAVY), ("SELF_TEST", C_AMBER), ("CONFIRMED ✓", C_EMERALD), ("ROLLED_BACK ↺", C_RED), ("FAILED ✕", C_RED)]

    for i, (st, col) in enumerate(row1):
        x = 0.55 + i * 2.50
        add_rect(s8, x, 1.38, 2.15, 0.62, col, rounded=True)
        add_text(s8, x + 0.05, 1.44, 2.05, 0.50, st, size=10.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, font=FONT_HEAD)
        if i < 4:
            add_text(s8, x + 2.15, 1.50, 0.35, 0.4, "➔", size=14, bold=True, color=C_MUTED, align=PP_ALIGN.CENTER)

    for i, (st, col) in enumerate(row2):
        x = 0.55 + i * 2.50
        add_rect(s8, x, 2.22, 2.15, 0.62, col, rounded=True)
        add_text(s8, x + 0.05, 2.28, 2.05, 0.50, st, size=10.5, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, font=FONT_HEAD)
        if i < 2:
            add_text(s8, x + 2.15, 2.34, 0.35, 0.4, "➔", size=14, bold=True, color=C_MUTED, align=PP_ALIGN.CENTER)
        elif i == 2:
            add_text(s8, x + 2.15, 2.34, 0.35, 0.4, "/", size=14, bold=True, color=C_RED, align=PP_ALIGN.CENTER)

    # Kiri: Tabel 7 Skenario Uji OTA
    add_text(s8, 0.55, 3.04, 7.4, 0.32, "Hasil Verifikasi 7 Skenario Uji OTA (hasil/ota_status_T-OTA-01..07.log)", size=12.5, bold=True, color=C_NAVY, font=FONT_HEAD)
    add_table(s8, 0.55, 3.40, 7.65, 3.50,
              ["Kode", "Skenario Pengujian OTA", "Mekanisme & Hasil"],
              [
                  ["T-OTA-01", "Alur normal sukses + self-test", "SHA-256 cocok → CONFIRMED (LULUS)"],
                  ["T-OTA-02", "Hash SHA-256 rusak / dimodifikasi", "Ditolak sebelum boot → FAILED (LULUS)"],
                  ["T-OTA-03", "Unduhan terputus di tengah jalan", "Resume/timeout aman → FAILED (LULUS)"],
                  ["T-OTA-04", "Percobaan downgrade versi lama", "Ditolak anti-downgrade SemVer (LULUS)"],
                  ["T-OTA-05", "Gagal self-test pasca-boot", "Trigger ROLLED_BACK otomatis (LULUS)"],
                  ["T-OTA-06", "Simulasi crash / watchdog timeout", "Kembali ke partisi stabil (LULUS)"],
                  ["T-OTA-07", "Perangkat coba publish ota/offer", "Diblokir ACL Mosquitto deny write (LULUS)"],
              ],
              col_widths=[1.05, 3.20, 3.40], font_size=9.5)

    # Kanan: Partisi A/B & Bukti Nirkabel Nyata
    add_card(s8, 8.42, 3.04, 4.36, 3.86, "Partisi A/B & Bukti OTA Nirkabel Nyata", C_EMERALD)
    add_bullets(s8, 8.58, 3.58, 4.05, 3.22, [
        ("Tabel Partisi Terpadu: ", "otadata (0xd000), factory (1 MB), ota_0 (1 MB), ota_1 (1 MB) pada 16 MB Flash."),
        ("SHA-256 Murni no_std: ", "esp32/src/iot/sha256.rs memverifikasi fw_checksum biner sebelum menandai slot baru bootable."),
        ("Bukti OTA Nirkabel Nyata: ", "ESP32-S3 berhasil memperbarui firmware secara nirkabel via ThingsBoard Cloud dari v1.2.1 (LED Merah) → v1.2.2 (LED Biru, 616.736 B)."),
        ("Registri 5C: ", "ota_server.py mencatat kampanye & status ROLLED_BACK di hasil/registri_firmware.csv."),
    ], size=11, space_after=6)

    add_notes(s8, """
POIN BICARA (~1 menit):
- Keamanan OTA adalah komponen kritis dalam tugas ini. Kami mengimplementasikan mesin keadaan OTA 10-state di esp32/src/iot/ota_fsm.rs dan verifikasi SHA-256 murni no_std di sha256.rs.
- Firmware baru tidak pernah langsung dipakai: harus lolos cek anti-downgrade, verifikasi SHA-256 utuh, ditulis ke partisi cadangan (ota_0 atau ota_1 sebesar 1 MB per slot), lalu menjalani SELF_TEST. Jika gagal, perangkat melakukan ROLLED_BACK ke versi stabil.
- Ketujuh skenario T-OTA-01 hingga T-OTA-07 sudah tercatat log-nya dari CPU ESP32, ditambah uji OTA nirkabel nyata lewat ThingsBoard Cloud dari v1.2.1 (Merah) ke v1.2.2 (Biru).
""")

    # =========================================================================
    # SLIDE 9: KELAS 5C — BROKER ACL, INGESTION V1-V8 & SQLITE
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "08 • Kelas 5C (Backend)", "Keamanan Broker ACL, Validasi Ingestion V1–V8 & Basis Data",
               "Menjaga integritas data masuk, menolak muatan cacat, dan mencegah duplikasi QoS 1", 9)

    # 3 Kolom Kartu
    add_card(s9, 0.55, 1.38, 3.88, 5.52, "1. Broker Mosquitto & ACL", C_DARK)
    add_bullets(s9, 0.72, 1.92, 3.55, 4.80, [
        ("Isolasi Per Perangkat: ", "Setiap device hanya boleh akses ruang nama iot5/{tenant}/{device_id}/# miliknya."),
        ("Blokir Serangan OTA: ", "Aturan eksplisit deny write pada topik ota/offer dan ota/chunk bagi klien perangkat (T-SEC-03 LULUS)."),
        ("Otentikasi Sandi: ", "allow_anonymous false dengan berkas passwd lokal (diabaikan di .gitignore)."),
        ("Perangkat Tiruan M1/M2: ", "pelanggan_pencatat.py (logger iot5/#) & paket_ota_tiruan.py (dummy 8 KB deterministik)."),
    ], size=11.5, space_after=8)

    add_card(s9, 4.72, 1.38, 3.88, 5.52, "2. Ingestion V1–V8 & Surat Mati", C_TEAL)
    add_bullets(s9, 4.88, 1.92, 3.55, 4.80, [
        ("Validasi Deklaratif: ", "Memeriksa muatan terhadap platform/skema/muatan_v1.0.json pada seluruh 7 subtopik."),
        ("5 Kategori Surat Mati Teruji: ", "json_tidak_sah, versi_tidak_dikenal, medan_hilang, id_tidak_cocok, terlalu_besar."),
        ("Tanpa Kehilangan Bukti: ", "Pesan ditolak tidak dibuang diam-diam — disimpan utuh beserta topik, waktu terima, & alasan di tabel surat_mati."),
        ("Hasil Uji T-ING-01..05: ", "46 pesan ESP32 diterima (0 ditolak) + 5 pesan uji cacat tertangkap 100% di surat mati."),
    ], size=11.5, space_after=8)

    add_card(s9, 8.89, 1.38, 3.89, 5.52, "3. Skema Basis Data SQLite", C_EMERALD)
    add_bullets(s9, 9.05, 1.92, 3.55, 4.80, [
        ("Pemisahan Tabel Rapi: ", "Tabel terpisah untuk telemetri inferensi, status perangkat, kejadian OTA, dan surat_mati."),
        ("Deduplikasi Level DB: ", "Kendala UNIQUE(device_id, msg_id) menolak paket ulang QoS 1 otomatis (T-MQTT-04: 5 duplikat dibuang)."),
        ("Integritas Waktu & Data: ", "Saat ts_sync = false memakai waktu terima platform; penanda synthetic & di_luar_rentang = 1 menyaring data uji."),
        ("Migrasi Terkendali: ", "skema.sql + migrasi/001_init.sql & 002_kelengkapan_5c.sql (T-DB-01..03 LULUS)."),
    ], size=11.5, space_after=8)

    add_notes(s9, """
POIN BICARA (~1 menit):
- Sekarang kita masuk ke sisi Kelas 5C (Platform). Arsitekturnya terdiri dari 3 lapisan pertahanan data:
- Pertama, Broker Mosquitto dengan ACL ketat: perangkat tidak boleh saling mengintip dan diblokir menulis ke topik OTA offer/chunk.
- Kedua, Layanan Ingestion Python yang memvalidasi setiap pesan memakai aturan V1 sampai V8. Pesan rusak tidak dibuang begitu saja melainkan diisolasi ke tabel surat_mati untuk audit.
- Ketiga, Basis data SQLite dengan deduplikasi QoS 1 langsung di level constraint UNIQUE(device_id, msg_id) sehingga pengiriman ulang jaringan tidak pernah menggandakan data statistik.
""")

    # =========================================================================
    # SLIDE 10: KELAS 5C — DASBOR OPERASIONAL D1-D6 (VERCEL & LOKAL)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, "09 • Kelas 5C (Dasbor)", "Dasbor Operasional D1–D6: Live Cloud Vercel & Lokal",
               "Pemantauan real-time status perangkat, versi firmware telemetri, OTA, dan kesehatan penerimaan", 10)

    # Grid 6 Panel D1..D6 (2 baris × 3 kolom)
    d_panels = [
        ("D1 • Status 3 Keadaan Perangkat", "Membedakan Daring, Luring Terkendali, & Luring Hilang Kontak (LWT). Dilengkapi perbaikan deteksi offline nyata 12–18 dtk!", C_EMERALD),
        ("D2 • Versi Firmware Telemetri", "Menampilkan fw_version langsung dari paket telemetri perangkat (v1.2.2) — BUKAN dari registri unggahan.", C_TEAL),
        ("D3 • Deret Waktu Berjendela", "Grafik sensor & hasil inferensi dengan filter jendela waktu 15 menit, 1 jam, 24 jam, dan semua data.", C_NAVY),
        ("D4 • Kemajuan OTA & Deteksi Mandek", "Status kampanye OTA, daftar biner firmware, serta peringatan otomatis jika perangkat mandek > 15 menit.", C_AMBER),
        ("D5 • Kesehatan Penerimaan & Surat Mati", "Penghitung pesan Diterima, Ditolak, Duplikat, persentase penolakan, serta daftar alasan penolakan V1–V8.", C_RED),
        ("D6 • Alarm Aktif Tersanitasi", "Alarm offline, OTA mandek, dan lonjakan surat mati; seluruh teks di-escape untuk mencegah XSS.", C_CYAN),
    ]
    for idx, (dt, dd, col) in enumerate(d_panels):
        row = idx // 3
        col_i = idx % 3
        x = 0.55 + col_i * 4.18
        y = 1.40 + row * 2.15
        add_rect(s10, x, y, 3.92, 1.92, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
        add_rect(s10, x, y, 3.92, 0.38, col)
        add_text(s10, x + 0.14, y + 0.05, 3.65, 0.28, dt, size=11, bold=True, color=C_WHITE, font=FONT_HEAD)
        add_text(s10, x + 0.14, y + 0.48, 3.65, 1.32, dd, size=11, color=C_TEXT)

    # Banner 3 Akses Dasbor
    add_rect(s10, 0.55, 5.82, 12.23, 1.12, C_DARK, rounded=True)
    add_text(s10, 0.78, 5.90, 11.8, 0.30, "3 ANTARMUKA DASBOR AKTIF & TERINTEGRASI", size=11.5, bold=True, color=C_CYAN, font=FONT_HEAD)
    add_text(s10, 0.78, 6.22, 11.8, 0.62,
             "1. Cloud Live (Vercel): https://enose-robusta-dashboard5.vercel.app  (API /api/cloud, /api/platform/d1-d6, /api/platform/all-results — token aman via Env Vars)\n"
             "2. Lokal Backend Rust: http://127.0.0.1:3000  (WebSocket + ThingsBoard + Eksplorator 5A/5C)    |    3. Dasbor SQLite 5C: http://127.0.0.1:8050",
             size=10.8, color=C_WHITE)

    add_notes(s10, """
POIN BICARA (~1 menit):
- Seluruh 6 kebutuhan wajib dasbor D1 hingga D6 sudah diimplementasikan dan lulus uji T-DSH-01 sampai T-DSH-03.
- Perhatikan dua hal yang sering ditanyakan dosen: pertama pada D2, versi firmware (v1.2.2) dibaca langsung dari laporan telemetri perangkat, bukan asumsi server; kedua pada D1, kami memastikan status offline benar-benar bekerja dalam 12–18 detik begitu ESP32 dicabut dayanya.
- Dasbor ini bisa dibuka langsung secara publik di enose-robusta-dashboard5.vercel.app untuk demo live, maupun secara lokal di port 3000 dan 8050.
""")

    # =========================================================================
    # SLIDE 11: KELAS 5C — STATISTIK 6 KELOMPOK & LAPORAN PDF OTOMATIS
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, "10 • Kelas 5C (Statistik)", "Statistik 6 Kelompok & Pembangkitan Laporan PDF Otomatis",
               "Rantai 1-perintah deterministik dengan uji Mann-Whitney U + Bonferroni + sanitasi anti-injeksi", 11)

    # Kiri Atas: Grafik Statistik 5C
    add_rect(s11, 0.55, 1.36, 7.15, 3.55, C_WHITE, border_color=C_BORDER, border_pt=1.0, rounded=True)
    s11.shapes.add_picture(str(IMG / "chart_platform_5c.png"), Inches(0.63), Inches(1.44), width=Inches(6.98))

    # Kiri Bawah: Pipeline 1-Perintah
    add_rect(s11, 0.55, 5.08, 7.15, 1.85, C_WHITE, border_color=C_TEAL, border_pt=1.2, rounded=True)
    add_rect(s11, 0.55, 5.08, 7.15, 0.36, C_DARK)
    add_text(s11, 0.70, 5.12, 6.85, 0.28, "Rantai Laporan 1-Perintah (laporan_otomatis/jalankan.ps1 & .sh)", size=11, bold=True, color=C_WHITE, font=FONT_HEAD)
    add_text(s11, 0.70, 5.52, 6.85, 0.44,
             "SQL (filter synthetic=0 & rentang) ➔ agregasi.py ➔ statistik.py ➔ gnuplot (.gp) ➔ bangkit_nilai.py (nilai.tex) ➔ pdflatex -no-shell-escape",
             size=10, bold=True, color=C_TEAL, font=FONT_MONO)
    add_bullets(s11, 0.70, 6.00, 6.85, 0.85, [
        ("T-REP-02 (Determinisme): ", "2× eksekusi menghasilkan SHA-256 stat.json 100% identik (2d0c84c7a9eb9c39...)."),
        ("T-SEC-01..02 (Anti-Injeksi): ", "Karakter berbahaya (&, \\, $, %) di-escape + flag wajib -no-shell-escape."),
    ], size=10.5, space_after=3)

    # Kanan: Ringkasan 6 Kelompok Statistik Tabel 12.1
    add_card(s11, 7.92, 1.36, 4.86, 5.57, "6 Kelompok Statistik (Tabel 12.1 Panduan)", C_EMERALD)
    add_bullets(s11, 8.08, 1.90, 4.55, 4.88, [
        ("Kel. 1 • Kesehatan Penerimaan: ", "41 diterima, 5 ditolak (9,8%), 5 duplikat dibuang."),
        ("Kel. 2 • Ketersediaan Perangkat: ", "Proporsi daring per perangkat (0%–100%) & total detik luring."),
        ("Kel. 3 • Sebaran Label Inferensi: ", "Distribusi kelas gas global & per perangkat (etanol, aseton, dll.)."),
        ("Kel. 4 • Latensi Ujung-ke-Ujung: ", "Median 155 ms | p95 187,75 ms | Maks 190 ms."),
        ("Kel. 5 • Kampanye OTA: ", "Rekap berhasil (1), rollback (1), gagal (0), & durasi rata-rata per state."),
        ("Kel. 6 • Uji Hipotesis Antarperangkat: ", "Mann-Whitney U dua sisi + Bonferroni (p = 2,3×10⁻⁵), efek rank-biserial r = 0,911, bootstrap CI 95% [0,76; 1,00] + catatan hati-hati autokorelasi."),
    ], size=11, space_after=7)

    add_notes(s11, """
POIN BICARA (~1 menit):
- Untuk pengolahan analitik Kelas 5C, seluruh 6 kelompok statistik sesuai Tabel 12.1 panduan dihitung otomatis dari basis data SQLite melalui satu perintah jalankan.ps1.
- Perhatikan Kelompok 6: kami menggunakan uji non-parametrik Mann-Whitney U dua sisi dengan koreksi Bonferroni, dilengkapi ukuran efek rank-biserial dan selang kepercayaan bootstrap 95%, serta mencantumkan keterbatasan autokorelasi deret waktu sensor secara jujur.
- Keamanan laporan juga teruji (T-SEC-01..02): input teks disanitasi agar tidak memecah kompilasi LaTeX, kompilasi mewajibkan -no-shell-escape, dan dua kali eksekusi menghasilkan hash stat.json yang identik bit-per-bit.
""")

    # =========================================================================
    # SLIDE 12: MATRIKS PENGUJIAN & KEJUJURAN ILMIAH
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, "11 • Verifikasi & Integritas", "Rekap Matriks Pengujian & Pelaporan Jujur Butir Terbuka",
               "Selaras dengan Aturan Integritas I1–I7: melaporkan terverifikasi (LULUS) dan terbuka (BELUM) apa adanya", 12)

    # Kiri: LULUS
    add_card(s12, 0.55, 1.38, 6.25, 5.52, "✓ TERVERIFIKASI LULUS (Bukti Nyata di Repositori)", C_EMERALD)
    add_table(s12, 0.72, 1.92, 5.90, 4.78,
              ["Kelompok Uji", "Kode Pengujian", "Ringkasan Bukti"],
              [
                  ["Validasi Data 5A", "T-VAL-01..04", "13.910 brs, Nested CV, 2× hash identik"],
                  ["Inferensi ESP32", "T-INF-01..03", "99/100 cocok, Δ=0,0051, p95=274 µs"],
                  ["Replay & MQTT", "T-RPL-01, T-MQTT-01/04", "100 sampel replay, 46 msg 0 tolak, 5 dup"],
                  ["OTA FSM & Cloud", "T-OTA-01..07", "7 skenario log CPU + OTA v1.2.1→v1.2.2"],
                  ["Ingestion & DB", "T-ING-01..05, T-DB-01..03", "5 surat mati V1–V8, UNIQUE(dev,msg)"],
                  ["Dasbor & OTA Srv", "T-DSH-01..03, T-OTS-01..03", "D1–D6 live Vercel + registri CSV"],
                  ["Statistik & Aman", "T-STA-01/03, T-REP, T-SEC", "SHA stat.json identik, ACL, 0 leak Git"],
              ],
              col_widths=[1.48, 1.92, 2.50], font_size=9.5)

    # Kanan: BELUM (Jujur)
    add_card(s12, 7.05, 1.38, 5.73, 5.52, "⚠ BUTIR TERBUKA (Dilaporkan Jujur — Aturan I1–I7)", C_AMBER)
    add_bullets(s12, 7.22, 1.95, 5.40, 3.85, [
        ("T-LIV-01 (Sensor Fisik Mode Live): ", "12 sampel awal terekam 0,0000 karena rangkaian eksternal ADS1115/DHT22 belum terpasang saat uji USB — perlu kalibrasi ruang gas nyata."),
        ("I1–I6 (Integrasi 30 Menit Lintas Kelas): ", "Uji maraton 30 menit + 2 kali rollback flash A/B penuh melalui broker Mosquitto bersama papan 5A/5C masih dijadwalkan untuk berita acara integrasi."),
        ("Render Akhir gnuplot & pdflatex: ", "Mesin uji belum terpasang TeX Live & gnuplot; seluruh skrip .gp & dok/laporan.tex (573 baris) sudah diaudit otomatis 0 error sitasi/sintaks."),
        ("Rotasi Token Perangkat: ", "Disarankan me-regenerate token ThingsBoard di cloud sebelum arsip pengumpulan final."),
    ], size=11.3, space_after=9)

    add_rect(s12, 7.22, 5.95, 5.40, 0.78, C_SOFT_BLUE, border_color=C_TEAL, border_pt=1.0, rounded=True)
    add_text(s12, 7.34, 6.02, 5.16, 0.64,
             "Prinsip Integritas: Tidak ada angka uji yang direkayasa — seluruh angka pada slide & dok/laporan.tex dapat diverifikasi ulang lewat skrip di GitHub.",
             size=10, bold=True, color=C_NAVY)

    add_notes(s12, """
POIN BICARA (~1 menit):
- Di panduan penugasan, Aturan Integritas I1–I7 menekankan kejujuran ilmiah: hal yang belum sempat dijalankan penuh wajib dilaporkan sebagai BELUM, bukan dikarang.
- Di sisi kiri adalah seluruh butir pengujian yang benar-benar sudah LULUS dengan bukti berkas nyata di repositori.
- Di sisi kanan adalah 4 butir terbuka yang kami laporkan transparan: pemasangan modul fisik ADS1115 untuk mode live, uji maraton integrasi 30 menit lintas kelas, kompilasi akhir PDF di mesin ber-LaTeX/gnuplot, serta rotasi token sebelum pengumpulan final.
""")

    # =========================================================================
    # SLIDE 13: SKENARIO DEMO LIVE SAAT PRESENTASI
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header(s13, "12 • Demo Live", "Rencana Demo Langsung di Depan Dosen (3 Menit)",
               "Alur demonstrasi aman, cepat, dan membuktikan sistem bekerja nyata ujung-ke-ujung", 13)

    demo_steps = [
        ("LANGKAH 1 (45 dtk)", "Status Live & Deteksi Offline", C_EMERALD,
         "• Buka https://enose-robusta-dashboard5.vercel.app\n"
         "• Tunjukkan ESP32-S3 status ONLINE (v1.2.2) via ThingsBoard.\n"
         "• Cabut daya/USB ESP32 → tunggu ~18 detik → tunjukkan status otomatis berubah OFFLINE!"),
        ("LANGKAH 2 (45 dtk)", "Eksplorator Hasil 5A & 5C (D1–D6)", C_TEAL,
         "• Gulir ke panel Platform 5A & 5C di dasbor yang sama.\n"
         "• Tunjukkan grafik Nested CV, Batch Drift B8–B10, Matriks Kerancuan 6×6, 100 Vektor ESP32 (99/100), dan tabel Surat Mati D5."),
        ("LANGKAH 3 (45 dtk)", "Audit Repo GitHub & Keamanan", C_NAVY,
         "• Buka https://github.com/melzerr/enose-robusta-dashboard5\n"
         "• Tunjukkan urutan commit: T-VAL-02 (manifes beku) → implementasi lengkap.\n"
         "• Tunjukkan 0 file .env/token di GitHub (token aman di Vercel Env Vars)."),
        ("LANGKAH 4 (Opsional)", "Verifikasi 5C / OTA ThingsBoard", C_AMBER,
         "• Jalankan `python tools/verifikasi_5c.py` di terminal laptop → semua uji 5C LULUS (<10 dtk).\n"
         "• (Jika Wi-Fi ruangan stabil) tunjukkan status firmware ThingsBoard v1.2.2 (LED Biru)."),
    ]
    for i, (step_lbl, st_head, col, body) in enumerate(demo_steps):
        row = i // 2
        col_i = i % 2
        x = 0.55 + col_i * 6.28
        y = 1.42 + row * 2.75
        add_rect(s13, x, y, 5.95, 2.48, C_WHITE, border_color=col, border_pt=1.5, rounded=True)
        add_rect(s13, x, y, 5.95, 0.46, col)
        add_text(s13, x + 0.16, y + 0.08, 2.0, 0.30, step_lbl, size=10.5, bold=True, color=RGBColor(224, 242, 254), font=FONT_HEAD)
        add_text(s13, x + 2.05, y + 0.08, 3.75, 0.30, st_head, size=12, bold=True, color=C_WHITE, font=FONT_HEAD)
        add_text(s13, x + 0.18, y + 0.58, 5.60, 1.78, body, size=11.5, color=C_TEXT)

    add_notes(s13, """
POIN BICARA & PANDUAN DEMO (~3 menit):
- Saat sampai slide ini, langsung beralih ke browser yang sudah membuka enose-robusta-dashboard5.vercel.app dan GitHub!
- Demo cabut daya ESP32 untuk membuktikan status berubah ONLINE → OFFLINE biasanya paling disukai penguji karena membuktikan data benar-benar live, bukan dummy statis.
- Jika Wi-Fi ruang kelas lambat, Anda tetap punya cadangan kuat: jalankan `python tools/verifikasi_5c.py` di laptop (offline 100%) untuk memperlihatkan seluruh uji otomatis 5C lulus di depan dosen.
""")

    # =========================================================================
    # SLIDE 14: KESIMPULAN & PENUTUP
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    set_slide_bg(s14, C_DARK)
    add_rect(s14, 0, 0, 0.18, 7.5, C_EMERALD)

    add_text(s14, 0.75, 0.65, 11.8, 0.55, "Kesimpulan & Penutup", size=34, bold=True, color=C_WHITE, font=FONT_HEAD)
    add_rect(s14, 0.75, 1.28, 3.2, 0.06, C_TEAL)

    conclusions = [
        ("1. Edge TinyML Terbukti Fisik (5A)", "Model int8 768 B (UCI D2, 6 gas) berjalan di ESP32-S3 dengan paritas 99/100 (Δ maks 0,0051) dan latensi p95 274 µs.", C_TEAL),
        ("2. Komunikasi & OTA Aman", "Kontrak MQTT v1.0 + ThingsBoard Wi-Fi + FSM OTA 10-keadaan ber-SHA-256 & partisi A/B terverifikasi (termasuk update nirkabel v1.2.1 → v1.2.2).", C_CYAN),
        ("3. Platform, Dasbor & Statistik (5C)", "Broker ACL, ingestion V1–V8, SQLite dedup, Dasbor D1–D6 live di Vercel, dan statistik 6 kelompok deterministik (0 leak kredensial).", C_EMERALD),
        ("4. Transparan & Reprodusibel", "Seluruh kode, data uji, laporan LaTeX (dok/laporan.tex), dan butir terbuka terdokumentasi jujur di GitHub.", C_AMBER),
    ]
    for i, (ct, cd, col) in enumerate(conclusions):
        y = 1.62 + i * 1.05
        add_rect(s14, 0.75, y, 11.8, 0.88, RGBColor(20, 34, 66), border_color=col, border_pt=1.2, rounded=True)
        add_text(s14, 0.96, y + 0.08, 11.4, 0.28, ct, size=12.5, bold=True, color=col, font=FONT_HEAD)
        add_text(s14, 0.96, y + 0.39, 11.4, 0.42, cd, size=11.5, color=RGBColor(226, 232, 240))

    # Box Tautan & Terima Kasih
    add_rect(s14, 0.75, 5.95, 7.6, 1.05, RGBColor(15, 29, 58), border_color=C_TEAL, border_pt=1.0, rounded=True)
    add_text(s14, 0.95, 6.03, 7.2, 0.88,
             "GitHub Repositori : https://github.com/melzerr/enose-robusta-dashboard5\n"
             "Dasbor Live Vercel : https://enose-robusta-dashboard5.vercel.app\n"
             "Laporan Lengkap   : dok/laporan.tex  |  Uji Otomatis: tools/verifikasi_5c.py",
             size=10.5, color=RGBColor(186, 230, 253), font=FONT_MONO)

    add_rect(s14, 8.60, 5.95, 3.95, 1.05, C_TEAL, rounded=True)
    add_text(s14, 8.70, 6.06, 3.75, 0.82, "Terima Kasih!\nSesi Tanya Jawab",
             size=18, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, font=FONT_HEAD)

    add_notes(s14, """
PENUTUP (~30 detik):
Demikian presentasi sistem IoT terintegrasi sensor gas Kelas 5A dan 5C dari kelompok kami.
Ringkasnya, rantai lengkap mulai dari pelatihan UCI D2 bebas kebocoran, eksekusi nyata model 768 byte berlatensi 274 mikrodetik di ESP32-S3, OTA aman, hingga dasbor D1–D6 live di Vercel dan pengolahan statistik deterministik telah kami verifikasi dengan kejujuran ilmiah penuh.
Terima kasih atas perhatian Bapak dan teman-teman, kami persilakan apabila ada pertanyaan atau ingin melihat demo lebih lanjut.
""")

    prs.save(OUT_PPTX)
    print(f"PPTX_OK -> {OUT_PPTX} ({len(prs.slides)} slides, {OUT_PPTX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_deck()
