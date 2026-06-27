"""
MediMinder Security — Encryption
Provides AES-256 encryption at rest for all health data.

Design:
 - Uses PBKDF2-HMAC-SHA256 to derive an encryption key from the user's PIN/passphrase.
 - SQLCipher handles database-level AES-256 encryption transparently.
 - This module also handles encrypting individual fields if needed (e.g., PDF files).
 - The encryption key is NEVER stored on disk — derived fresh from PIN on each unlock.

Security properties:
 - AES-256-CBC for file encryption
 - PBKDF2 with 100,000 iterations and a random per-installation salt
 - Salt stored in a separate non-sensitive config file
 - Key is held in memory only for the duration of the session
"""

import os
import base64
import hashlib
import secrets
from pathlib import Path
from typing import Optional
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding, hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend


# ─── Constants ────────────────────────────────────────────────────────────────

PBKDF2_ITERATIONS = 100_000          # NIST recommended minimum for PBKDF2-SHA256
KEY_LENGTH_BYTES = 32                # 256-bit AES key
SALT_LENGTH_BYTES = 32              # 256-bit salt
IV_LENGTH_BYTES = 16                # AES-CBC IV size
MEDIMINDER_DIR = Path.home() / ".mediminder"
SALT_FILE = MEDIMINDER_DIR / "salt.bin"   # Not sensitive — just random bytes


def get_or_create_salt() -> bytes:
    """
    Returns the per-installation salt.
    Creates a new cryptographically random salt on first run and saves it.
    The salt is NOT sensitive — it just prevents rainbow table attacks on the PIN.
    """
    MEDIMINDER_DIR.mkdir(parents=True, exist_ok=True)
    if SALT_FILE.exists():
        return SALT_FILE.read_bytes()
    salt = secrets.token_bytes(SALT_LENGTH_BYTES)
    SALT_FILE.write_bytes(salt)
    return salt


def derive_key(pin_or_passphrase: str, salt: Optional[bytes] = None) -> bytes:
    """
    Derives a 256-bit AES key from the user's PIN/passphrase using PBKDF2-HMAC-SHA256.
    
    Args:
        pin_or_passphrase: The user's PIN or passphrase (string)
        salt: Optional salt bytes. If None, uses the stored per-installation salt.
    
    Returns:
        32-byte AES key (held in memory only, never written to disk)
    """
    if salt is None:
        salt = get_or_create_salt()
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_LENGTH_BYTES,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
        backend=default_backend()
    )
    return kdf.derive(pin_or_passphrase.encode("utf-8"))


def encrypt_bytes(plaintext: bytes, key: bytes) -> bytes:
    """
    Encrypts bytes using AES-256-CBC with a random IV.
    Returns: IV (16 bytes) + encrypted ciphertext
    
    Args:
        plaintext: Raw bytes to encrypt
        key: 32-byte AES key (from derive_key)
    
    Returns:
        iv + ciphertext (both needed for decryption)
    """
    iv = secrets.token_bytes(IV_LENGTH_BYTES)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()
    return iv + ciphertext


def decrypt_bytes(encrypted: bytes, key: bytes) -> bytes:
    """
    Decrypts bytes previously encrypted with encrypt_bytes.
    
    Args:
        encrypted: IV + ciphertext (as returned by encrypt_bytes)
        key: 32-byte AES key (from derive_key)
    
    Returns:
        Original plaintext bytes
    
    Raises:
        ValueError: If decryption fails (wrong key or corrupted data)
    """
    iv = encrypted[:IV_LENGTH_BYTES]
    ciphertext = encrypted[IV_LENGTH_BYTES:]
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


def encrypt_file(file_path: Path, key: bytes) -> Path:
    """
    Encrypts a file in-place, appending .enc extension.
    Original file is securely deleted after encryption.
    
    Args:
        file_path: Path to the plaintext file
        key: 32-byte AES key
    
    Returns:
        Path to the encrypted file (original path + '.enc')
    """
    plaintext = file_path.read_bytes()
    encrypted = encrypt_bytes(plaintext, key)
    enc_path = file_path.with_suffix(file_path.suffix + ".enc")
    enc_path.write_bytes(encrypted)
    # Securely overwrite and delete original
    with open(file_path, "wb") as f:
        f.write(secrets.token_bytes(len(plaintext)))  # Overwrite with random data
    file_path.unlink()
    return enc_path


def decrypt_file(enc_path: Path, key: bytes, output_path: Optional[Path] = None) -> Path:
    """
    Decrypts a .enc file.
    
    Args:
        enc_path: Path to the .enc encrypted file
        key: 32-byte AES key
        output_path: Where to write decrypted file. Defaults to removing .enc extension.
    
    Returns:
        Path to the decrypted output file
    """
    encrypted = enc_path.read_bytes()
    plaintext = decrypt_bytes(encrypted, key)
    if output_path is None:
        # Remove the .enc extension
        output_path = enc_path.with_suffix("")
    output_path.write_bytes(plaintext)
    return output_path


def get_database_key_hex(pin_or_passphrase: str) -> str:
    """
    Returns the AES key as a hex string for use with SQLCipher.
    SQLCipher's PRAGMA key accepts a hex key via: PRAGMA key = \"x'<hex>'\";
    
    Args:
        pin_or_passphrase: User's PIN or passphrase
    
    Returns:
        64-character hex string (256-bit key)
    """
    key = derive_key(pin_or_passphrase)
    return key.hex()
