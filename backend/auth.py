import base64
import hashlib
import hmac
import json
import os
import time
from pwdlib import PasswordHash

# Password hashing system
password_hash = PasswordHash.recommended()
_token_secret = os.getenv("AUTOSHIELD_TOKEN_SECRET", "local-development-secret").encode()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)

def create_access_token(user_id: int, role: str) -> str:
    payload = json.dumps({"user_id": user_id, "role": role, "exp": int(time.time()) + 86400}, separators=(",", ":")).encode()
    encoded = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(_token_secret, encoded.encode(), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"

def decode_access_token(token: str) -> dict:
    try:
        encoded, signature = token.split(".", 1)
        expected = hmac.new(_token_secret, encoded.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid token")
        padding = "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode((encoded + padding).encode()))
        if payload["exp"] < time.time():
            raise ValueError("Token expired")
        return payload
    except (ValueError, KeyError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("Invalid authentication token") from exc