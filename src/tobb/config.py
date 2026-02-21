"""Configuration management for the tobb CLI."""

import base64
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


def _decode_jwt_payload(token: str) -> dict:
    """Decode the payload of a JWT without verifying the signature.

    JWTs are three base64url-encoded segments separated by dots:
    header.payload.signature — we only need the payload (claims).
    """
    parts = token.split(".")
    if len(parts) != 3:
        return {}
    # base64url requires padding to a multiple of 4
    payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
    raw = base64.urlsafe_b64decode(payload_b64)
    return json.loads(raw)


def _default_config_dir() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "tobb"


def _default_data_dir() -> Path:
    return Path("data")


class Settings(BaseSettings):
    # TOBB API (backend is api.bbld.io)
    api_base_url: str = "https://api.bbld.io"
    api_timeout: int = 30
    ocp_apim_subscription_key: str | None = None
    client_id: str | None = None
    account_nr: str | None = None

    # Auth
    email: str | None = None
    password: SecretStr | None = None
    jwt_token: SecretStr | None = None

    # Paths
    config_dir: Path = Field(default_factory=_default_config_dir)
    data_dir: Path = Field(default_factory=_default_data_dir)

    model_config = {"env_prefix": "TOBB_"}


def load_settings() -> Settings:
    settings = Settings()

    # Load config.json (non-secret settings like data_dir)
    config_file = settings.config_dir / "config.json"
    if config_file.exists():
        cfg = json.loads(config_file.read_text(encoding="utf-8"))
        for key, value in cfg.items():
            if hasattr(settings, key):
                field = settings.model_fields.get(key)
                if isinstance(value, str) and field and field.annotation is Path:
                    value = Path(value).expanduser()
                setattr(settings, key, value)

    # Load secrets.json (credentials + token + API keys)
    secrets_file = settings.config_dir / "secrets.json"
    if secrets_file.exists():
        data = json.loads(secrets_file.read_text(encoding="utf-8"))
        token = data.get("jwt_token")
        if token and not _is_token_expired(token):
            settings.jwt_token = SecretStr(token)
        if data.get("email"):
            settings.email = data["email"]
        if data.get("password"):
            settings.password = SecretStr(data["password"])
        if data.get("ocp_apim_subscription_key"):
            settings.ocp_apim_subscription_key = data["ocp_apim_subscription_key"]
        if data.get("client_id"):
            settings.client_id = data["client_id"]
        if data.get("account_nr"):
            settings.account_nr = data["account_nr"]
    return settings


def _is_token_expired(token: str) -> bool:
    """Check if a JWT is expired by reading its `exp` claim."""
    claims = _decode_jwt_payload(token)
    exp = claims.get("exp")
    if not exp:
        return True  # No exp claim — can't trust it
    return datetime.now(UTC) >= datetime.fromtimestamp(exp, tz=UTC)


def token_expiry(token: str) -> tuple[datetime | None, datetime | None]:
    """Return (issued_at, expires_at) from a JWT's `iat` and `exp` claims."""
    claims = _decode_jwt_payload(token)
    iat = claims.get("iat")
    exp = claims.get("exp")
    issued = datetime.fromtimestamp(iat, tz=UTC) if iat else None
    expires = datetime.fromtimestamp(exp, tz=UTC) if exp else None
    return issued, expires


def save_token(settings: Settings, token: str) -> None:
    settings.config_dir.mkdir(parents=True, exist_ok=True)
    secrets_file = settings.config_dir / "secrets.json"

    data: dict[str, str] = {}
    if secrets_file.exists():
        data = json.loads(secrets_file.read_text(encoding="utf-8"))

    data["jwt_token"] = token
    secrets_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # Restrictive perms on Unix
    if os.name == "posix":
        secrets_file.chmod(0o600)


def save_credentials(settings: Settings, email: str, password: str) -> None:
    settings.config_dir.mkdir(parents=True, exist_ok=True)
    secrets_file = settings.config_dir / "secrets.json"

    data: dict[str, str] = {}
    if secrets_file.exists():
        data = json.loads(secrets_file.read_text(encoding="utf-8"))

    data["email"] = email
    data["password"] = password
    secrets_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    if os.name == "posix":
        secrets_file.chmod(0o600)
