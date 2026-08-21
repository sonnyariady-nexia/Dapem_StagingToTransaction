# Migrasi Data Klaim Dapem

![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)
![Database](https://img.shields.io/badge/database-PostgreSQL-336791.svg)
![Status](https://img.shields.io/badge/status-production--ready-brightgreen.svg)

Repositori ini berisi skrip otomatisasi dan dokumentasi teknis untuk proses migrasi data otentikasi dan log transaksi **Dapem (Data Pensiun)**. Skrip ini secara khusus menangani **Tahap 2**: pemindahan data dari **Tabel Staging** ke **Tabel Utama (Operational/Production)** di database PostgreSQL setelah proses ekstraksi awal data *raw* dari sistem sumber **OutSystems** berhasil diselesaikan.

---

## 📋 Daftar Isi
- [Ikhtisar Sistem](#-ikhtisar-sistem)
- [Arsitektur & Alur Data](#-arsitektur--alur-data)
  - [Data Flow Diagram](#data-flow-diagram)
  - [Sequence Diagram](#sequence-diagram)
- [Pemetaan Tabel (Table Mapping)](#-pemetaan-tabel-table-mapping)
- [Keunggulan Teknis & Fitur](#-keunggulan-teknis--fitur)
- [Prasyarat & Instalasi](#-prasyarat--instalasi)
- [Panduan Pengoperasian](#-panduan-pengoperasian)
- [Struktur Repositori](#-struktur-repositori)

---

## 💡 Ikhtisar Sistem

Proses migrasi data klaim Dapem terbagi menjadi 2 tahapan berurutan:

1. **Tahap 1 (Ingestion Raw Data):** Ekstraksi dan pengisian data *raw* dari database sumber **OutSystems** ke tabel staging (`auth_dapem_prod` dan `auth_dapem_logs_prod`).
2. **Tahap 2 (Final Migration via `migrate_dapem.py`):** Pembersihan tabel tujuan (*truncate* dengan reset identitas) dan penyalinan data berbasis irisan kolom (*column matching*) ke tabel utama (`auth_dapem` dan `auth_dapem_logs`) secara atomik (*ACID compliant*).

---

## 🏗️ Arsitektur & Alur Data

### Data Flow Diagram

![Data Flow Diagram](images/data_flow_diagram.png)

```mermaid
flowchart LR
    subgraph OS ["1. SOURCE DATABASE (OutSystems)"]
        direction TB
        OS_DB[("OutSystems DB\n[Data Klaim Raw]")]
    end

    subgraph STG ["2. STAGING AREA (PostgreSQL)"]
        direction TB
        STG_AUTH["auth_dapem_prod\n(Staging Auth)"]
        STG_LOGS["auth_dapem_logs_prod\n(Staging Logs)"]
    end

    subgraph ENG ["3. MIGRATION ENGINE (Python)"]
        direction TB
        PY_SCRIPT[["migrate_dapem.py\n- Auto Column Matching\n- Atomic Transaction\n- Clean Identity Reset"]]
    end

    subgraph TGT ["4. TARGET PRODUCTION (PostgreSQL)"]
        direction TB
        TGT_AUTH[("auth_dapem\n[Main Auth Table]")]
        TGT_LOGS[("auth_dapem_logs\n[Main Logs Table]")]
    end

    OS_DB ==>|Ingestion Raw Data| STG_AUTH
    OS_DB ==>|Ingestion Raw Data| STG_LOGS

    STG_AUTH -->|1. Introspect & Validate| PY_SCRIPT
    STG_LOGS -->|1. Introspect & Validate| PY_SCRIPT

    PY_SCRIPT ==>|2. Truncate & Bulk Copy| TGT_AUTH
    PY_SCRIPT ==>|3. Truncate & Bulk Copy| TGT_LOGS

    style OS fill:#f5f5f5,stroke:#424242,stroke-width:2px,color:#212121
    style STG fill:#e3f2fd,stroke:#1565c0,stroke-width:2px,color:#0d47a1
    style ENG fill:#fff3e0,stroke:#ef6c00,stroke-width:3px,color:#e65100
    style TGT fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b5e20
```

---

### Sequence Diagram

![Sequence Diagram](images/sequence_diagram.png)

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Operator / DevOps
    participant Py as migrate_dapem.py
    participant PG as PostgreSQL (sigenta_dev)

    Admin->>Py: Eksekusi: python migrate_dapem.py
    Note over Py: Parse Connection String (Npgsql -> psycopg2)
    Py->>PG: Connect & Begin Transaction (autocommit=False)
    
    rect rgb(227, 242, 253)
        note over Py, PG: Tahap 1: Migrasi auth_dapem_prod -> auth_dapem
        Py->>PG: Introspeksi Kolom (information_schema.columns)
        PG-->>Py: Return Kolom (source & target)
        Py->>Py: Hitung Irisan Kolom (common_cols)
        Py->>PG: SELECT COUNT(*) FROM auth_dapem_prod
        PG-->>Py: Return Total Row Count
        Py->>PG: TRUNCATE TABLE auth_dapem RESTART IDENTITY CASCADE
        Py->>PG: INSERT INTO auth_dapem SELECT (common_cols) FROM auth_dapem_prod
        PG-->>Py: Return Inserted Count
    end

    rect rgb(232, 245, 233)
        note over Py, PG: Tahap 2: Migrasi auth_dapem_logs_prod -> auth_dapem_logs
        Py->>PG: Introspeksi Kolom (information_schema.columns)
        PG-->>Py: Return Kolom (source & target)
        Py->>Py: Hitung Irisan Kolom (common_cols)
        Py->>PG: SELECT COUNT(*) FROM auth_dapem_logs_prod
        PG-->>Py: Return Total Row Count
        Py->>PG: TRUNCATE TABLE auth_dapem_logs RESTART IDENTITY CASCADE
        Py->>PG: INSERT INTO auth_dapem_logs SELECT (common_cols) FROM auth_dapem_logs_prod
        PG-->>Py: Return Inserted Count
    end

    alt Semua Langkah Berhasil
        Py->>PG: COMMIT Transaction
        PG-->>Py: Transaction Committed
        Py-->>Admin: Log Sukses: "MIGRASI DATA BERHASIL SELESAI!"
    else Terjadi Error / Failure
        Py->>PG: ROLLBACK Transaction
        PG-->>Py: Transaction Cancelled
        Py-->>Admin: Log Error Traceback (Exit Code 1)
    end

    Py->>PG: Close Cursor & Close Connection
```

---

## 🗂️ Pemetaan Tabel (Table Mapping)

| No | Tabel Sumber (Staging) | Tabel Tujuan (Target Operasional) | Fungsi Data |
|---|---|---|---|
| 1 | `auth_dapem_prod` | `auth_dapem` | Master Data Otentikasi Dapem |
| 2 | `auth_dapem_logs_prod` | `auth_dapem_logs` | Log & Histori Transaksi Otentikasi |

---

## ⚡ Keunggulan Teknis & Fitur

1. **Flexible Connection Parser:** Memecah connection string C# / Npgsql standar secara dinamis menjadi dictionary konfigurasi `psycopg2`.
2. **Schema Auto-Matching:** Menggunakan `information_schema.columns` untuk mencocokkan kolom secara otomatis antar tabel sumber dan target, mencegah kegagalan akibat ketidakcocokan kolom (*schema drift*).
3. **In-Database High-Speed Bulk Transfer:** Menggunakan sintaks SQL native `INSERT INTO ... SELECT ...`, memindahkan data di level server database tanpa membebankan RAM pada lingkungan Python.
4. **Clean Identity Reset:** Eksekusi `RESTART IDENTITY CASCADE` saat `TRUNCATE` memastikan urutan serial ID bersih dan konsisten dengan constraint foreign key.
5. **Full Atomic Transaction:** Menjamin prinsip ACID. Seluruh tabel dimigrasikan dalam satu unit transaksi tunggal. Kegagalan pada salah satu tahap akan memicu `ROLLBACK` menyeluruh.

---

## 🛠️ Prasyarat & Instalasi

### Prasyarat System
- **Python 3.8+**
- Database **PostgreSQL** (`sigenta_dev`)

### Instalasi Dependencies
Instal driver PostgreSQL untuk Python:
```bash
pip install psycopg2-binary
```

---

## 🚀 Panduan Pengoperasian

1. **Pastikan Data Staging Terisi:** Pastikan proses ekstraksi data dari OutSystems ke tabel `auth_dapem_prod` dan `auth_dapem_logs_prod` telah selesai.
2. **Jalankan Skrip Migrasi:**
   ```bash
   python migrate_dapem.py
   ```
3. **Verifikasi Console Log:**
   ```text
   2026-08-21 11:20:00 [INFO] Menghubungkan ke database PostgreSQL: sigenta_dev@localhost:5432 ...
   2026-08-21 11:20:01 [INFO] --- Memulai Migrasi: auth_dapem_prod -> auth_dapem ---
   2026-08-21 11:20:01 [INFO] Berhasil menyalin X baris ke auth_dapem.
   2026-08-21 11:20:02 [INFO] --- Memulai Migrasi: auth_dapem_logs_prod -> auth_dapem_logs ---
   2026-08-21 11:20:02 [INFO] Berhasil menyalin Y baris ke auth_dapem_logs.
   2026-08-21 11:20:02 [INFO] =========================================
   2026-08-21 11:20:02 [INFO] MIGRASI DATA BERHASIL SELESAI DENGAN SUKSES!
   2026-08-21 11:20:02 [INFO] =========================================
   ```

---

## 📁 Struktur Repositori

```text
.
├── README.md                          # Dokumentasi utama repositori GitHub
├── MIGRATION_DOCUMENTATION.md         # Dokumentasi teknis & arsitektur mendalam
├── MIGRATION_DOCUMENTATION.pdf        # File PDF dokumentasi teknis ber-diagram
├── README.pdf                         # File PDF README ber-diagram
├── images/                            # Assets diagram grafis visual
│   ├── data_flow_diagram.png
│   └── sequence_diagram.png
├── migrate_dapem.py                   # Skrip utama migrasi data PostgreSQL
└── data migrasi compare_hasil.xlsx   # Data pembanding / hasil rekonsiliasi
```
