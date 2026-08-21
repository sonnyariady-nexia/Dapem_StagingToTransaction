import asyncio
import os
from playwright.async_api import async_playwright

# Mermaid HTML Template for high quality PNG export
HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
    <style>
        body {{
            margin: 0;
            padding: 30px;
            background-color: #ffffff;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            display: inline-block;
        }}
        .diagram-container {{
            background: #ffffff;
            border-radius: 12px;
            padding: 30px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.08);
            border: 1px solid #e1e4e8;
        }}
        .diagram-title {{
            font-size: 20px;
            font-weight: 700;
            color: #1a237e;
            margin-bottom: 20px;
            text-align: center;
            border-bottom: 2px solid #3f51b5;
            padding-bottom: 10px;
        }}
        .mermaid {{
            display: flex;
            justify-content: center;
        }}
    </style>
</head>
<body>
    <div class="diagram-container">
        <div class="diagram-title">{title}</div>
        <div class="mermaid">
        {mermaid_code}
        </div>
    </div>

    <script>
        mermaid.initialize({{
            startOnLoad: true,
            theme: 'neutral',
            themeVariables: {{
                fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
                primaryColor: '#e3f2fd',
                primaryTextColor: '#0d47a1',
                primaryBorderColor: '#1e88e5',
                lineColor: '#1565c0',
                secondaryColor: '#f3e5f5',
                tertiaryColor: '#e8f5e9'
            }},
            flowchart: {{ htmlLabels: true, curve: 'basis' }},
            sequence: {{ useMaxWidth: true, showSequenceNumbers: true }}
        }});
    </script>
</body>
</html>
"""

DATA_FLOW_MERMAID = """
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
"""

SEQUENCE_MERMAID = """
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
"""

async def generate_images():
    images_dir = r"c:\Project\MigrasiDataKlaimDapem\images"
    os.makedirs(images_dir, exist_ok=True)

    diagrams = [
        ("data_flow_diagram.png", "Diagram Alur Data Migrasi (OutSystems -> Staging -> Target)", DATA_FLOW_MERMAID),
        ("sequence_diagram.png", "Diagram Sekuens Eksekusi Skrip migrate_dapem.py", SEQUENCE_MERMAID)
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        for filename, title, code in diagrams:
            html_content = HTML_TEMPLATE.format(title=title, mermaid_code=code)
            temp_html_path = os.path.join(images_dir, f"temp_{filename}.html")
            
            with open(temp_html_path, "w", encoding="utf-8") as f:
                f.write(html_content)
                
            page = await browser.new_page(device_scale_factor=2) # 2x scale for high DPI sharpness
            file_url = f"file:///{os.path.abspath(temp_html_path).replace('\\', '/')}"
            await page.goto(file_url, wait_until="networkidle")
            await page.wait_for_timeout(2000)
            
            # Clip screenshot to container element
            element = await page.query_selector(".diagram-container")
            output_png_path = os.path.join(images_dir, filename)
            await element.screenshot(path=output_png_path, omit_background=True)
            
            if os.path.exists(temp_html_path):
                os.remove(temp_html_path)
                
            print(f"Generated diagram image: {output_png_path}")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(generate_images())
