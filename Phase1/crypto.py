import os
from argon2.low_level import hash_secret_raw, Type
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def derive_master_key(password: bytes, salt: bytes, mem: int = 262144, time: int = 3, parallel: int = 4) -> bytes:
    """Derives a 32-byte Master Key using Argon2id."""
    return hash_secret_raw(
        secret=password,
        salt=salt,
        time_cost=time,
        memory_cost=mem,
        parallelism=parallel,
        hash_len=32,
        type=Type.ID
    )

def encrypt_data(key: bytes, plaintext: bytes, aad: bytes = b"") -> bytes:
    """Encrypts data using AES-256-GCM."""
    aesgcm = AESGCM(key)
    nonce = os.urandom(12) # AES-GCM standard nonce is exactly 12 bytes
    ciphertext = aesgcm.encrypt(nonce, plaintext, aad)
    return nonce + ciphertext # Prepend nonce so we can extract it during decryption

def decrypt_data(key: bytes, encrypted_data: bytes, aad: bytes = b"") -> bytes:
    """Decrypts data using AES-256-GCM."""
    aesgcm = AESGCM(key)
    nonce = encrypted_data[:12] # Extract the 12-byte nonce
    ciphertext = encrypted_data[12:] # The rest is the actual encrypted data
    return aesgcm.decrypt(nonce, ciphertext, aad)
