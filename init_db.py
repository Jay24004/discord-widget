import asyncio
import os
import sys
import asyncpg
from config import DB_HOST, DB_PORT, DB_DATABASE, DB_USER, DB_PASSWORD

async def init_database(max_retries: int = 30, retry_delay: float = 2.0):
    if not all([DB_HOST, DB_PORT, DB_DATABASE, DB_USER]):
        print("[init_db] Incomplete database configuration (host, port, database, or user missing). Skipping initialization.")
        return

    print(f"[init_db] Connecting to PostgreSQL at {DB_HOST}:{DB_PORT}/{DB_DATABASE} (user: {DB_USER})...")

    conn = None
    for attempt in range(1, max_retries + 1):
        try:
            conn = await asyncpg.connect(
                host=DB_HOST,
                port=int(DB_PORT),
                database=DB_DATABASE,
                user=DB_USER,
                password=DB_PASSWORD or "",
                timeout=10,
            )
            print("[init_db] Connected to PostgreSQL successfully.")
            break
        except Exception as e:
            if attempt < max_retries:
                print(f"[init_db] Waiting for PostgreSQL ({e}). Retrying in {retry_delay}s... (attempt {attempt}/{max_retries})")
                await asyncio.sleep(retry_delay)
            else:
                print(f"[init_db] ERROR: Could not connect to PostgreSQL after {max_retries} attempts: {e}")
                sys.exit(1)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    possible_paths = [
        os.path.join(base_dir, "db", "init.db"),
        os.path.join(base_dir, "init.db"),
        os.path.join(base_dir, "db", "init.sql"),
        os.path.join(base_dir, "init.sql"),
    ]

    schema_path = None
    for path in possible_paths:
        if os.path.isfile(path):
            schema_path = path
            break

    if not schema_path:
        print(f"[init_db] ERROR: Schema file not found. Checked: {possible_paths}")
        await conn.close()
        sys.exit(1)

    print(f"[init_db] Applying database schema from {schema_path}...")
    try:
        with open(schema_path, "r", encoding="utf-8") as f:
            schema_sql = f.read()

        await conn.execute(schema_sql)
        print("[init_db] Database schema applied successfully.")
    except Exception as e:
        print(f"[init_db] ERROR: Failed to execute schema: {e}")
        await conn.close()
        sys.exit(1)
    finally:
        await conn.close()

def main():
    asyncio.run(init_database())

if __name__ == "__main__":
    main()
