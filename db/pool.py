import asyncpg
from config import DB_HOST, DB_PORT, DB_DATABASE, DB_USER, DB_PASSWORD
from security.encryption import encrypt_token, _fernet
from cryptography.fernet import InvalidToken

def _is_encrypted(val: str) -> bool:
    if not val:
        return True
    try:
        _fernet.decrypt(val.encode("utf-8"))
        return True
    except (InvalidToken, Exception):
        return False

async def migrate_encrypt_tokens(pool):
    """One-time migration to encrypt any plaintext tokens in oauth_tokens table."""
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT account_id, access_token, refresh_token FROM oauth_tokens")
            for row in rows:
                account_id = row["account_id"]
                access_token = row["access_token"]
                refresh_token = row["refresh_token"]

                access_needs_enc = not _is_encrypted(access_token)
                refresh_needs_enc = not _is_encrypted(refresh_token) if refresh_token else False

                if access_needs_enc or refresh_needs_enc:
                    new_access = encrypt_token(access_token) if access_needs_enc else access_token
                    new_refresh = encrypt_token(refresh_token) if refresh_needs_enc and refresh_token else refresh_token

                    await conn.execute(
                        """
                        UPDATE oauth_tokens
                        SET access_token = $2, refresh_token = $3, updated_at = NOW()
                        WHERE account_id = $1
                        """,
                        account_id, new_access, new_refresh
                    )
                    print(f"Migrated tokens to encrypted format for account {account_id}")
    except Exception as e:
        print(f"Error during token encryption migration: {e}")

async def init_db(app):
    if not all([DB_HOST, DB_PORT, DB_DATABASE, DB_USER]):
        print("Database details are incomplete, skipping pool creation.")
        app['db_pool'] = None
        return
        
    try:
        app['db_pool'] = await asyncpg.create_pool(
            host=DB_HOST,
            port=int(DB_PORT),
            database=DB_DATABASE,
            user=DB_USER,
            password=DB_PASSWORD or "",
            min_size=1,
            max_size=10
        )
        print("PostgreSQL connection pool established successfully.")
        # Run token encryption migration on startup
        await migrate_encrypt_tokens(app['db_pool'])
    except Exception as e:
        print(f"Error establishing PostgreSQL connection pool: {e}")
        app['db_pool'] = e  # Store the error message to display in UI

async def close_db(app):
    if 'db_pool' in app and isinstance(app['db_pool'], asyncpg.Pool):
        await app['db_pool'].close()
        print("PostgreSQL connection pool closed.")
