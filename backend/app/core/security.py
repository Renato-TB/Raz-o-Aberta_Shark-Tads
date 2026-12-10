"""Utilitários criptográficos para senhas (PBKDF2-HMAC-SHA256) e tokens de sessão."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from .config import settings

PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    """Gera hash seguro com salt aleatório usando PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Valida senha em tempo constante contra hash armazenado."""
    try:
        alg, iter_str, salt, expected = stored_hash.split("$", 3)
        if alg != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(derived, expected)


def create_access_token(payload: dict, ttl_seconds: int = 86400) -> str:
    """Cria token assinado HMAC-SHA256 com expiração."""
    data = {**payload, "exp": int(time.time()) + ttl_seconds}
    encoded = base64.urlsafe_b64encode(
        json.dumps(data, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).decode("ascii")
    sig = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded}.{sig}"


def decode_access_token(token: str) -> dict | None:
    """Verifica assinatura e expiração de um token HMAC-SHA256."""
    try:
        encoded, sig = token.split(".", 1)
    except ValueError:
        return None
    expected = hmac.new(
        settings.auth_secret.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        # Restaura padding base64 caso removido
        pad = "=" * (-len(encoded) % 4)
        raw = base64.urlsafe_b64decode(encoded + pad).decode("utf-8")
        data = json.loads(raw)
    except Exception:
        return None
    if int(data.get("exp", 0)) < int(time.time()):
        return None
    return data
