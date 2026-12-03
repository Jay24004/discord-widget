import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# OAuth App Credentials
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = os.getenv(
    "SPOTIFY_REDIRECT_URI", "http://localhost:8080/callback"
)

DISCORD_ID = os.getenv("DISCORD_ID") or "1524093183640993922"
DISCORD_SECRET = os.getenv("DISCORD_SECRET")
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DISCORD_REDIRECT_URI = (
    os.getenv("DISCORD_REDIRECT_URI") or "http://localhost:8080/callback"
)

PORT = int(os.getenv("PORT", 8080))
HOST = os.getenv("HOST", "0.0.0.0")

# PostgreSQL configuration variables
DB_HOST = os.getenv("POSTGRES_HOST") or os.getenv("POSTGRESS_HOST")
DB_PORT = os.getenv("POSTGRES_PORT") or os.getenv("POSTGRESS_PORT")
DB_DATABASE = os.getenv("POSTGRES_DATABASE") or os.getenv("POSTGRESS_DATEBASE")
DB_USER = os.getenv("POSTGRES_USER") or os.getenv("POSTGRESS_USER")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD") or os.getenv("POSTGRESS_PASSWORD")

# Timezone used to decide what a "day" is for listening streaks (IANA name, e.g. Asia/Kolkata)
STATS_TIMEZONE = os.getenv("STATS_TIMEZONE", "UTC")

# A pause shorter than this keeps the listening session open (seconds)
SESSION_GRACE_SECONDS = int(os.getenv("SESSION_GRACE_SECONDS", 600))

# Artist photo cache: one lookup per interval while idle; a 429 pauses it for the cooldown
ARTIST_CACHE_INTERVAL_SECONDS = int(os.getenv("ARTIST_CACHE_INTERVAL_SECONDS", 60))
ARTIST_CACHE_COOLDOWN_SECONDS = int(os.getenv("ARTIST_CACHE_COOLDOWN_SECONDS", 24 * 3600))

# Scope setups
DISCORD_SCOPE = "identify sdk.social_layer_presence"
SPOTIFY_SCOPE = "user-read-private user-top-read user-read-recently-played user-read-currently-playing user-read-playback-state user-modify-playback-state"

# Encryption key setup (Fernet symmetric encryption)
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
if not ENCRYPTION_KEY:
    ENCRYPTION_KEY = Fernet.generate_key().decode("utf-8")
    try:
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        with open(env_path, "a", encoding="utf-8") as f:
            f.write(f"\nENCRYPTION_KEY={ENCRYPTION_KEY}\n")
        print("Generated new ENCRYPTION_KEY and saved to .env")
    except Exception as e:
        print(
            f"Warning: Could not save ENCRYPTION_KEY to .env (using in-memory key): {e}"
        )
