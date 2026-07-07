from cryptography.fernet import Fernet, InvalidToken
from config import ENCRYPTION_KEY

# Initialize Fernet cipher suite
_fernet = Fernet(ENCRYPTION_KEY.encode("utf-8") if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY)

def encrypt_token(token: str) -> str:
    """Encrypts a plaintext string token using AES-128-CBC via Fernet."""
    if not token:
        return token
    return _fernet.encrypt(token.encode("utf-8")).decode("utf-8")

def decrypt_token(ciphertext: str) -> str:
    """Decrypts a ciphertext token back to plaintext. Falls back gracefully if plaintext."""
    if not ciphertext:
        return ciphertext
    try:
        return _fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except (InvalidToken, Exception):
        # If decryption fails (e.g., token was stored as plaintext prior to migration), return as is
        return ciphertext
