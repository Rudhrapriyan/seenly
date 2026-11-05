"""AES-256-GCM for Publora API keys and the VAPID private key. Stored as base64(iv || ciphertext+tag),
byte-for-byte the same format as Crypto.java, so rows written by the Java app decrypt here and back."""
import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config


def _key():
    raw = base64.b64decode(config.ENC_KEY.strip()) if config.ENC_KEY.strip() else b""
    if len(raw) != 32:
        raise RuntimeError("SEENLY_ENC_KEY must be 32 bytes, base64. Generate: openssl rand -base64 32")
    return AESGCM(raw)


def encrypt(plain: str) -> str:
    iv = os.urandom(12)
    return base64.b64encode(iv + _key().encrypt(iv, plain.encode(), None)).decode()


