import hashlib
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

# Configure Argon2id with production parameters
# type=argon2id, memory_cost=65536 (64MB), time_cost=3, parallelism=2
ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16
)

def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return ph.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False

def hash_token(raw_token: str) -> str:
    """
    Produce a deterministic SHA-256 hash of tokens (refresh tokens, pairing codes).
    Prevents plaintext storage in the database while allowing constant-time indexed lookup.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
