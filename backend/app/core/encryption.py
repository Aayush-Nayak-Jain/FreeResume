"""Application-Level Encryption at Rest for PII & Resume Payloads (Module 8 / Phase 8).

Uses Fernet (AES-128-CBC + HMAC-SHA256 authenticated encryption) derived from
ENCRYPTION_KEY (or SECRET_KEY) so stored resume text and extracted personal data
are persisted as ciphertext in the database.
"""

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import JSON, Text
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from app.core.config import settings

ENCRYPTION_PREFIX = "enc::v1::"
JSON_ENVELOPE_KEY = "__encrypted__"


def _get_fernet() -> Fernet:
    """Derives a deterministic 32-byte URL-safe Fernet key from config secrets."""
    raw_secret = settings.encryption_key or settings.secret_key
    digest = hashlib.sha256(raw_secret.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_text(plaintext: str) -> str:
    """Encrypts a string with Fernet and prepends version prefix."""
    if not plaintext:
        return plaintext
    if plaintext.startswith(ENCRYPTION_PREFIX):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return f"{ENCRYPTION_PREFIX}{token}"


def decrypt_text(ciphertext: str) -> str:
    """Decrypts a prefixed Fernet string; passes through unencrypted legacy values safely."""
    if not ciphertext or not ciphertext.startswith(ENCRYPTION_PREFIX):
        return ciphertext
    token = ciphertext[len(ENCRYPTION_PREFIX) :]
    try:
        return _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return ""


class EncryptedText(TypeDecorator[str]):
    """SQLAlchemy TypeDecorator that transparently encrypts TEXT columns at rest."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return encrypt_text(value)

    def process_result_value(self, value: str | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        return decrypt_text(value)


class EncryptedJSON(TypeDecorator[Any]):
    """SQLAlchemy TypeDecorator storing encrypted JSON payloads inside JSON/JSONB columns."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Dialect) -> Any:
        if value is None:
            return None
        serialized = json.dumps(value, ensure_ascii=False)
        return {JSON_ENVELOPE_KEY: encrypt_text(serialized)}

    def process_result_value(self, value: Any, dialect: Dialect) -> Any:
        if value is None:
            return None
        if isinstance(value, dict) and JSON_ENVELOPE_KEY in value:
            decrypted = decrypt_text(str(value[JSON_ENVELOPE_KEY]))
            if not decrypted:
                return {}
            return json.loads(decrypted)
        return value
