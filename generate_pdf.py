import os
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#666666"))
        
        # Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(54, 800, "Dokumentasi Migrasi Data Klaim Dapem — OutSystems ke Production")
            self.setStrokeColor(colors.HexColor("#DDDDDD"))
            self.setLineWidth(0.5)
            self.line(54, 792, 541, 792)

        # Footer
        self.setStrokeColor(colors.HexColor("#DDDDDD"))
        self.setLineWidth(0.5)
        self.line(54, 45, 541, 45)
        
        page_text = f"Halaman {self._pageNumber} dari {page_count}"
        self.drawRightString(541, 30, page_text)
        self.drawString(54, 30, "Confidential — Internal IT Documentation")
        self.restoreState()

def create_pdf(pdf_path):
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor("#1A237E"),
        spaceAfter=8
    )
    
    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0D47A1"),
        spaceAfter=15
    )

    h1_style = ParagraphStyle(
        'SectionH1',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#1565C0"),
        spaceBefore=16,
        spaceAfter=8,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'SectionH2',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#283593"),
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'BodyDark',
        parent=styles['BodyText'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#212121"),
        spaceAfter=8
    )

    bullet_style = ParagraphStyle(
        'BulletText',
        parent=body_style,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=4
    )

    code_style = ParagraphStyle(
        'CodeStyle',
        parent=styles['Code'],
        fontName='Courier',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#D81B60"),
        backColor=colors.HexColor("#F5F5F5"),
        borderColor=colors.HexColor("#E0E0E0"),
        borderWidth=0.5,
        borderPadding=6,
        spaceBefore=6,
        spaceAfter=8
    )

    diagram_box_style = ParagraphStyle(
        'DiagramBox',
        parent=body_style,
        fontName='Courier-Bold',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1B5E20"),
        alignment=0
    )

    story = []

    # Title Banner
    story.append(Paragraph("Dokumentasi Migrasi Data Klaim Dapem", title_style))
    story.append(Paragraph("Pemindahan Data Staging ke Tabel Utama (Production / Operasional)", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1565C0"), spaceAfter=15))

    # Overview
    story.append(Paragraph("1. Ikhtisar Sistem (Overview)", h1_style))
    story.append(Paragraph(
        "Dokumen ini menjelaskan alur kerja teknis, arsitektur data, serta pengoperasian skrip migrasi "
        "<b>migrate_dapem.py</b>. Skrip ini berfungsi memindahkan data hasil ekstraksi dari <b>Tabel Staging</b> "
        "ke <b>Tabel Utama (Production)</b> pada database PostgreSQL (<i>sigenta_dev</i>).",
        body_style
    ))
    story.append(Paragraph("Proses migrasi keseluruhan dibagi menjadi dua tahapan berurutan:", body_style))
    story.append(Paragraph("• <b>Tahap 1 (Ingestion / Pre-requisite):</b> Data <i>raw</i> dari sistem sumber <b>OutSystems</b> diekstrak dan disalin ke tabel staging (<code>auth_dapem_prod</code> dan <code>auth_dapem_logs_prod</code>).", bullet_style))
    story.append(Paragraph("• <b>Tahap 2 (Final Copy / Skrip Python):</b> Skrip <code>migrate_dapem.py</code> secara atomik mengosongkan tabel tujuan (<i>truncate restart identity</i>), mencocokkan skema kolom, dan menyalin seluruh data ke tabel operasional (<code>auth_dapem</code> dan <code>auth_dapem_logs</code>).", bullet_style))

    story.append(Spacer(1, 10))

    # Architecture & Diagrams
    story.append(Paragraph("2. Diagram Arsitektur & Alur Data", h1_style))
    
    story.append(Paragraph("A. Data Flow Diagram (End-to-End Pipeline)", h2_style))
    dfd_content = [
        [Paragraph("<b>[Sistem Sumber OutSystems]</b><br/>OutSystems Source DB", diagram_box_style),
         Paragraph("<b>---> Ingestion Raw Data ---></b>", body_style),
         Paragraph("<b>[Tahap 1: Staging]</b><br/>• auth_dapem_prod<br/>• auth_dapem_logs_prod", diagram_box_style)],
        [Paragraph("", body_style), Paragraph("", body_style), Paragraph("<b>|</b><br/><b>| 1. Introspeksi & Matching</b><br/><b>v</b>", body_style)],
        [Paragraph("<b>[Tabel Operasional / Production]</b><br/>• auth_dapem<br/>• auth_dapem_logs", diagram_box_style),
         Paragraph("<b><--- 2. Truncate & Bulk Copy <---</b>", body_style),
         Paragraph("<b>[Tahap 2: Skrip Python]</b><br/>migrate_dapem.py Engine", diagram_box_style)]
    ]
    dfd_table = Table(dfd_content, colWidths=[170, 140, 170])
    dfd_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,0), colors.HexColor("#F5F5F5")),
        ('BACKGROUND', (2,0), (2,0), colors.HexColor("#E1F5FE")),
        ('BACKGROUND', (0,2), (0,2), colors.HexColor("#E8F5E9")),
        ('BACKGROUND', (2,2), (2,2), colors.HexColor("#FFF3E0")),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E0E0E0")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#BDBDBD")),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(dfd_table)

    story.append(Spacer(1, 12))

    story.append(Paragraph("B. Diagram Sekuens Eksekusi Skrip (Sequence Diagram)", h2_style))
    seq_steps = [
        ["No", "Aktor / Komponen", "Aksi / Langkah Kerja", "Detail Teknis"],
        ["1", "Operator -> Python", "Menjalankan Skrip", "Exec: python migrate_dapem.py"],
        ["2", "Python Engine", "Parse Connection String", "Mengonversi Npgsql string ke dict psycopg2"],
        ["3", "Python -> PostgreSQL", "Buka Transaksi Database", "Koneksi ke sigenta_dev (autocommit=False)"],
        ["4", "Tabel 1: Master Auth", "Migrasi auth_dapem_prod -> auth_dapem", "• Get matching columns via information_schema<br/>• SELECT COUNT(*)<br/>• TRUNCATE TABLE auth_dapem RESTART IDENTITY CASCADE<br/>• INSERT INTO auth_dapem SELECT (cols) FROM auth_dapem_prod"],
        ["5", "Tabel 2: Logs", "Migrasi auth_dapem_logs_prod -> auth_dapem_logs", "• Get matching columns<br/>• SELECT COUNT(*)<br/>• TRUNCATE TABLE auth_dapem_logs RESTART IDENTITY CASCADE<br/>• INSERT INTO auth_dapem_logs SELECT (cols) FROM auth_dapem_logs_prod"],
        ["6", "PostgreSQL", "Commit Transaksi (Sukses)", "conn.commit() jika semua langkah berhasil"],
        ["7", "Exception Handler", "Rollback Transaksi (Error)", "conn.rollback() jika terjadi kegagalan/exception"]
    ]
    
    seq_table_data = []
    for row in seq_steps:
        seq_table_data.append([
            Paragraph(f"<b>{row[0]}</b>", body_style),
            Paragraph(f"<b>{row[1]}</b>", body_style),
            Paragraph(row[2], body_style),
            Paragraph(row[3], body_style)
        ])
    
    seq_table = Table(seq_table_data, colWidths=[28, 120, 140, 192])
    seq_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1565C0")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (0,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#BDBDBD")),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    
    # Change text color for header row cells
    for i in range(4):
        seq_table_data[0][i].style.textColor = colors.white
        
    story.append(seq_table)

    story.append(Spacer(1, 14))

    # Pemetaan Tabel
    story.append(Paragraph("3. Pemetaan Tabel (Table Mapping)", h1_style))
    map_data = [
        ["No", "Tabel Sumber (Staging)", "Tabel Tujuan (Production)", "Deskripsi Fungsi Data"],
        ["1", "auth_dapem_prod", "auth_dapem", "Master data otentikasi klaim Dapem"],
        ["2", "auth_dapem_logs_prod", "auth_dapem_logs", "Histori & log transaksi otentikasi Dapem"]
    ]
    map_table_data = []
    for row in map_data:
        map_table_data.append([
            Paragraph(f"<b>{row[0]}</b>", body_style),
            Paragraph(f"<code>{row[1]}</code>", body_style),
            Paragraph(f"<code>{row[2]}</code>", body_style),
            Paragraph(row[3], body_style)
        ])
    
    map_table = Table(map_table_data, colWidths=[30, 140, 140, 170])
    map_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#283593")),
        ('ALIGN', (0,0), (0,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#BDBDBD")),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    for i in range(4):
        map_table_data[0][i].style.textColor = colors.white
    story.append(map_table)

    story.append(Spacer(1, 14))

    # Analisis Teknis
    story.append(Paragraph("4. Keunggulan Teknis & Mekanisme Skrip", h1_style))
    story.append(Paragraph("• <b>Parsing Connection String Otomatis:</b> Fungsi <code>parse_connection_string()</code> mengonversi format Npgsql (C#) menjadi dictionary parameter PostgreSQL driver <code>psycopg2</code> secara instan.", bullet_style))
    story.append(Paragraph("• <b>Introspeksi & Auto-Matching Skema Kolom:</b> Fungsi <code>get_columns()</code> membaca `information_schema.columns` untuk mendeteksi irisan kolom (<i>common columns</i>) antara tabel sumber dan tujuan. Hal ini menjamin migrasi tidak error meskipun ada perbedaan kolom minor.", bullet_style))
    story.append(Paragraph("• <b>Bulk Transfer In-Database:</b> Sintaks SQL <code>INSERT INTO target (cols) SELECT cols FROM source</code> mengeksekusi penyalinan data langsung di server PostgreSQL, memberikan kecepatan maksimal dan konsumsi RAM Python 0%.", bullet_style))
    story.append(Paragraph("• <b>Pembersihan Identitas Reset (TRUNCATE CASCADE):</b> Menggunakan perintah <code>TRUNCATE TABLE target RESTART IDENTITY CASCADE</code> untuk memastikan nilai auto-increment ID disetel ulang dari 1.", bullet_style))
    story.append(Paragraph("• <b>Transaksi Atomik (ACID):</b> Seluruh skrip berjalan di bawah transaksi tunggal (<code>autocommit=False</code>). Apabila terjadi masalah pada salah satu tabel, database akan melakukan <code>rollback()</code> secara utuh.", bullet_style))

    story.append(Spacer(1, 14))

    # Cara Pengoperasian
    story.append(Paragraph("5. Panduan Pengoperasian", h1_style))
    story.append(Paragraph("<b>Prasyarat:</b> Python 3.8+ & library <code>psycopg2-binary</code>.", body_style))
    story.append(Paragraph("<b>Perintah Eksekusi:</b>", body_style))
    story.append(Paragraph("python migrate_dapem.py", code_style))
    
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"PDF successfully created at: {pdf_path}")

if __name__ == "__main__":
    pdf_output = r"c:\Project\MigrasiDataKlaimDapem\Dokumentasi_Migrasi_Dapem.pdf"
    create_pdf(pdf_output)
