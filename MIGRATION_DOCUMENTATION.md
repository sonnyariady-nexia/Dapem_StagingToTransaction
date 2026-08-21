# Dokumentasi Pemindahan Data Staging ke Tabel Utama (Migrasi Klaim Dapem)

Dokumen ini berisi penjelasan teknis, skema alur data, diagram proses, serta panduan pengoperasian untuk skrip migrasi `migrate_dapem.py`. Skrip ini bertugas memindahkan data dari **Tabel Staging** ke **Tabel Utama (Operational/Production)** setelah proses migrasi awal data *raw* dari sumber **OutSystems** ke tabel staging selesai dilakukan.

---

## 1. Ikhtisar Alur Sistem (Overview)

Proses migrasi data dilakukan dalam dua tahap utama:
1. **Tahap 1 (Pre-requisite):** Ekstraksi dan migrasi *Raw Data* dari sistem sumber **OutSystems** ke dalam tabel staging PostgreSQL (`auth_dapem_prod` dan `auth_dapem_logs_prod`).
2. **Tahap 2 (Proses Skrip `migrate_dapem.py`):** Pembersihan tabel tujuan (*truncate*) dan pemindahan data secara presisi (*column matching*) dari tabel staging ke tabel utama (`auth_dapem` dan `auth_dapem_logs`) dalam satu transaksi atomik.

---

## 2. Diagram Alur Data & Sekuens

### A. Diagram Alur End-to-End (Data Flow Diagram)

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

### B. Diagram Sekuens Eksekusi `migrate_dapem.py`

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

## 3. Detail Pemetaan Tabel (Table Mapping)

| No | Tabel Sumber (Staging) | Tabel Tujuan (Target/Production) | Deskripsi Data |
|---|---|---|---|
| 1 | `auth_dapem_prod` | `auth_dapem` | Data utama otentikasi / data master Dapem |
| 2 | `auth_dapem_logs_prod` | `auth_dapem_logs` | Data riwayat / log transaksi otentikasi Dapem |

---

## 4. Analisis Fitur & Keunggulan Teknis Skrip

### 1. **Parsing Connection String Otomatis (`parse_connection_string`)**
   - Mendukung format connection string C# / Npgsql (seperti `Host=...;Port=...;Database=...;Username=...;Password=...`).
   - Mengonversi format tersebut menjadi parameter dictionary yang kompatibel secara native dengan driver `psycopg2`.

### 2. **Dinamis Auto-Matching Kolom (`get_columns`)**
   - Menggunakan query `information_schema.columns` untuk mendeteksi struktur kolom pada tabel sumber dan tabel target secara otomatis.
   - Mengambil irisan kolom yang cocok (*matching columns*). Keunggulannya: Jika ada kolom sistem/tambahan yang berbeda antar tabel, migrasi tidak akan mengalami error *column mismatch*.

### 3. **Pembersihan Identitas & Integritas Relasional**
   - Eksekusi `TRUNCATE TABLE "{target_table}" RESTART IDENTITY CASCADE;`:
     - `RESTART IDENTITY`: Mereset urutan ID auto-increment / serial agar dimulai kembali dari awal.
     - `CASCADE`: Mengosongkan data terkait jika terdapat *foreign key constraint* dependent.

### 4. **Salin Data Langsung di Level Database (Bulk In-Database Copy)**
   - Menggunakan syntax SQL: `INSERT INTO target (cols) SELECT cols FROM source;`
   - Memindahkan data secara langsung di dalam server database PostgreSQL tanpa menarik data ke memori Python, sehingga proses migrasi sangat cepat dan hemat RAM.

### 5. **Transaksi Atomik (ACID Compliant)**
   - Menggunakan `autocommit = False`.
   - Proses migrasi kedua tabel berada di bawah transaksi yang sama. Jika migrasi tabel kedua gagal, perubahan pada tabel pertama akan di-*rollback* secara otomatis sehingga tidak ada kondisi data parsial / korup.

---

## 5. Prasyarat & Cara Pengoperasian

### Prasyarat
1. **Python 3.x** terpasang pada lingkungan eksekusi.
2. Library driver PostgreSQL `psycopg2` atau `psycopg2-binary`:
   ```bash
   pip install psycopg2-binary
   ```
3. Data pada tabel staging (`auth_dapem_prod` dan `auth_dapem_logs_prod`) telah terisi lengkap dari proses *ingestion* OutSystems.

### Cara Eksekusi Skrip
Jalankan skrip utama dari terminal / command prompt:
```bash
python migrate_dapem.py
```

### Output Logs
- Skrip akan menampilkan progress migrasi baris demi baris, jumlah baris yang disalin, serta status akhir transaksi (*commit/rollback*).
