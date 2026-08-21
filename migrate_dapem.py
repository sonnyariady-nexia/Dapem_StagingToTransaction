import psycopg2
import logging
import sys

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

# Connection string yang diberikan
RAW_CONN_STRING = "Host=localhost;Port=5432;Database=sigenta_dev;Username=appuser;Password=AppPass123;Pooling=true;Include Error Detail=true"

def parse_connection_string(conn_str: str) -> dict:
    """
    Mengubah connection string format C# / Npgsql menjadi dictionary parameter untuk psycopg2.
    """
    param_map = {
        "host": "host",
        "port": "port",
        "database": "dbname",
        "username": "user",
        "user id": "user",
        "user": "user",
        "password": "password"
    }
    
    config = {}
    pairs = conn_str.split(";")
    for pair in pairs:
        if not pair.strip() or "=" not in pair:
            continue
        key, val = pair.split("=", 1)
        key_lower = key.strip().lower()
        if key_lower in param_map:
            config[param_map[key_lower]] = val.strip()
            
    return config

def get_columns(cursor, table_name: str) -> list[str]:
    """
    Mendapatkan daftar kolom dari sebuah tabel pada schema public.
    """
    query = """
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position;
    """
    cursor.execute(query, (table_name,))
    return [row[0] for row in cursor.fetchall()]

def migrate_table(cursor, source_table: str, target_table: str):
    """
    Melakukan truncate pada tabel tujuan dan menyalin seluruh data dari tabel sumber.
    """
    logging.info(f"--- Memulai Migrasi: {source_table} -> {target_table} ---")
    
    # 1. Dapatkan kolom yang cocok antara source dan target
    source_cols = get_columns(cursor, source_table)
    target_cols = get_columns(cursor, target_table)
    
    if not source_cols:
        raise ValueError(f"Tabel sumber '{source_table}' tidak ditemukan atau tidak memiliki kolom.")
    if not target_cols:
        raise ValueError(f"Tabel tujuan '{target_table}' tidak ditemukan atau tidak memiliki kolom.")
        
    common_cols = [col for col in source_cols if col in target_cols]
    if not common_cols:
        raise ValueError(f"Tidak ada kolom yang cocok antara '{source_table}' dan '{target_table}'.")
        
    cols_str = ", ".join([f'"{col}"' for col in common_cols])
    logging.info(f"Kolom yang dikirim ({len(common_cols)} kolom): {cols_str}")

    # 2. Hitung jumlah data di tabel asal sebelum migrasi
    cursor.execute(f'SELECT COUNT(*) FROM "{source_table}";')
    source_count = cursor.fetchone()[0]
    logging.info(f"Jumlah baris di {source_table}: {source_count}")

    # 3. Truncate tabel tujuan
    logging.info(f"Melakukan TRUNCATE pada tabel tujuan: {target_table}")
    cursor.execute(f'TRUNCATE TABLE "{target_table}" RESTART IDENTITY CASCADE;')

    # 4. Insert data dari tabel sumber ke tabel tujuan
    if source_count > 0:
        logging.info(f"Memindahkan data dari {source_table} ke {target_table}...")
        insert_query = f'INSERT INTO "{target_table}" ({cols_str}) SELECT {cols_str} FROM "{source_table}";'
        cursor.execute(insert_query)
        migrated_count = cursor.rowcount
        logging.info(f"Berhasil menyalin {migrated_count} baris ke {target_table}.")
    else:
        logging.info(f"Tabel {source_table} kosong. Tidak ada data yang disalin.")

def main():
    conn_params = parse_connection_string(RAW_CONN_STRING)
    logging.info(f"Menghubungkan ke database PostgreSQL: {conn_params.get('dbname')}@{conn_params.get('host')}:{conn_params.get('port')} ...")
    
    try:
        conn = psycopg2.connect(**conn_params)
        conn.autocommit = False # Menggunakan transaksi
        cursor = conn.cursor()
        
        # Migrasi auth_dapem_prod -> auth_dapem
        migrate_table(cursor, "auth_dapem_prod", "auth_dapem")
        
        # Migrasi auth_dapem_logs_prod -> auth_dapem_logs
        migrate_table(cursor, "auth_dapem_logs_prod", "auth_dapem_logs")
        
        # Commit seluruh transaksi
        conn.commit()
        logging.info("=========================================")
        logging.info("MIGRASI DATA BERHASIL SELESAI DENGAN SUKSES!")
        logging.info("=========================================")
        
    except Exception as e:
        if 'conn' in locals() and conn:
            conn.rollback()
            logging.error("Terjadi kesalahan. Transaksi di-rollback!")
        logging.exception(f"Error migrasi: {e}")
        sys.exit(1)
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()
        if 'conn' in locals() and conn:
            conn.close()

if __name__ == "__main__":
    main()
