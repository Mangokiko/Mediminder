"""
MediMinder Security Package
Provides encryption at rest and PIN-based authentication.

Security model:
 - All PHI (Personal Health Information) is stored encrypted on the local device
 - AES-256 encryption with keys derived from user PIN via PBKDF2-HMAC-SHA256
 - No health data is ever transmitted to external servers
 - Only non-identifying drug codes (RxCUI) are sent to NIH APIs
"""

from .encryption import (
    derive_key,
    encrypt_bytes,
    decrypt_bytes,
    encrypt_file,
    decrypt_file,
    get_database_key_hex,
    get_or_create_salt,
)
from .auth import AuthManager

__all__ = [
    "derive_key",
    "encrypt_bytes",
    "decrypt_bytes",
    "encrypt_file",
    "decrypt_file",
    "get_database_key_hex",
    "get_or_create_salt",
    "AuthManager",
]
