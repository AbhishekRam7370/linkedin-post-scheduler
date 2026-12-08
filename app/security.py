from cryptography.fernet import Fernet, InvalidToken
from datetime import datetime, timedelta, timezone
import hashlib
from sqlalchemy import delete, select
from app.database import SessionLocal
from app.models import OAuthState
from app.config import get_settings


def _fernet() -> Fernet:
    key = get_settings().token_encryption_key
    if not key:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not configured")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY must be a valid Fernet key") from exc


def encrypt_token(token: str) -> str:
    return _fernet().encrypt(token.encode("utf-8")).decode("ascii")


def decrypt_token(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Stored LinkedIn credential cannot be decrypted") from exc


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def store_oauth_state(state: str, browser_nonce: str) -> None:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with SessionLocal() as db:
        db.execute(delete(OAuthState).where(OAuthState.expires_at <= now))
        db.add(OAuthState(
            state_hash=_sha256(state),
            session_hash=_sha256(browser_nonce),
            created_at=now,
            expires_at=now + timedelta(minutes=10),
        ))
        db.commit()


def consume_oauth_state(state: str, browser_nonce: str) -> bool:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with SessionLocal() as db:
        record = db.scalar(select(OAuthState).where(
            OAuthState.state_hash == _sha256(state),
            OAuthState.session_hash == _sha256(browser_nonce),
            OAuthState.expires_at > now,
        ))
        if record is None:
            return False
        db.delete(record)
        db.commit()
        return True
