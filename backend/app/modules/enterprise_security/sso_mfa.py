"""M26.02-M26.03 Federated SSO (SAML 2.0 / OIDC) & Policy-Driven MFA (TOTP + Replay Protection)."""
import base64
import hashlib
import hmac
import struct
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, DateTime, Integer, JSON, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SsoProviderConfig(Base):
    """M26.02 SAML 2.0 / OIDC Federation Configuration."""
    __tablename__ = "m26_sso_providers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"SSO_{uuid.uuid4().hex[:8].upper()}"
    )
    provider_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    protocol: Mapped[str] = mapped_column(String(16), nullable=False)  # SAML_2_0, OIDC
    issuer: Mapped[str] = mapped_column(String(256), nullable=False)
    audience: Mapped[str] = mapped_column(String(256), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), default="development", nullable=False)
    enforce_sso: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_local_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    certificate_ref: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SsoReplayCache(Base):
    """Prevents SAML assertion ID / OIDC nonce replay attacks."""
    __tablename__ = "m26_sso_replay_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    token_or_assertion_id: Mapped[str] = mapped_column(String(256), unique=True, nullable=False, index=True)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MfaEnrollment(Base):
    """M26.03 MFA Enrollment (TOTP / WEBAUTHN / IDP_MFA) with replay protection."""
    __tablename__ = "m26_mfa_enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"MFA_{uuid.uuid4().hex[:10].upper()}"
    )
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    factor_type: Mapped[str] = mapped_column(String(32), default="TOTP", nullable=False)  # TOTP, WEBAUTHN, IDP_MFA
    secret_ref: Mapped[str] = mapped_column(String(256), nullable=False)  # secret:// reference or encrypted ref, never logged
    last_used_timestep: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


def compute_totp_code(base32_secret: str, timestep: int) -> str:
    """RFC 6238 TOTP (HMAC-SHA1, 6 digits, 30-second window)."""
    key = base64.b32decode(base32_secret.upper() + "=" * ((8 - len(base32_secret) % 8) % 8))
    msg = struct.pack(">Q", timestep)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{code_int % 1_000_000:06d}"


class SsoAndMfaService:
    """Validates federated SSO assertions/tokens and enforces replay-safe MFA."""

    @staticmethod
    async def configure_sso_provider(
        db: AsyncSession,
        provider_code: str,
        protocol: str,
        issuer: str,
        audience: str,
        environment: str = "development",
        enforce_sso: bool = True,
        allow_local_fallback: bool = False,
        certificate_ref: Optional[str] = None,
    ) -> SsoProviderConfig:
        if environment.lower() == "production" and allow_local_fallback:
            raise ValueError(
                "Security policy violation: production SSO cannot allow silent local fallback."
            )
        cfg = SsoProviderConfig(
            provider_code=provider_code.upper(),
            protocol=protocol.upper(),
            issuer=issuer,
            audience=audience,
            environment=environment.lower(),
            enforce_sso=enforce_sso,
            allow_local_fallback=allow_local_fallback,
            certificate_ref=certificate_ref,
        )
        db.add(cfg)
        await db.flush()
        await db.refresh(cfg)
        return cfg

    @staticmethod
    async def validate_federated_assertion(
        db: AsyncSession,
        provider_code: str,
        assertion_or_nonce_id: str,
        issuer: str,
        audience: str,
        subject_id: str,
        expires_at_epoch: int,
        signature_valid: bool,
        now_epoch: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Validate SAML assertion / OIDC ID token claims with strict replay protection."""
        cfg = (
            await db.execute(
                select(SsoProviderConfig).where(
                    SsoProviderConfig.provider_code == provider_code.upper(),
                    SsoProviderConfig.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if cfg is None:
            raise ValueError(f"Unknown or inactive SSO provider: {provider_code}")
        if not signature_valid:
            raise ValueError("Invalid SSO assertion/token signature.")
        if issuer != cfg.issuer:
            raise ValueError(f"Issuer mismatch: expected {cfg.issuer}, got {issuer}")
        if audience != cfg.audience:
            raise ValueError(f"Audience mismatch: expected {cfg.audience}, got {audience}")

        curr = now_epoch if now_epoch is not None else int(time.time())
        if expires_at_epoch <= curr:
            raise ValueError("SSO assertion/token has expired.")

        seen = (
            await db.execute(
                select(SsoReplayCache).where(
                    SsoReplayCache.token_or_assertion_id == assertion_or_nonce_id
                )
            )
        ).scalar_one_or_none()
        if seen is not None:
            raise ValueError("SSO assertion/nonce replay detected.")

        db.add(
            SsoReplayCache(
                provider_code=cfg.provider_code,
                token_or_assertion_id=assertion_or_nonce_id,
            )
        )
        await db.flush()
        return {
            "authenticated": True,
            "provider_code": cfg.provider_code,
            "protocol": cfg.protocol,
            "subject_id": subject_id,
        }

    @staticmethod
    async def enroll_mfa(
        db: AsyncSession, user_id: str, factor_type: str, secret_ref: str
    ) -> MfaEnrollment:
        rec = MfaEnrollment(
            user_id=user_id,
            factor_type=factor_type.upper(),
            secret_ref=secret_ref,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def verify_totp(
        db: AsyncSession,
        user_id: str,
        code: str,
        base32_secret: str,
        now_epoch: Optional[int] = None,
        max_attempts: int = 5,
    ) -> Dict[str, Any]:
        """Verify 6-digit TOTP with rate-limiting and replay protection."""
        enr = (
            await db.execute(
                select(MfaEnrollment).where(
                    MfaEnrollment.user_id == user_id,
                    MfaEnrollment.factor_type == "TOTP",
                    MfaEnrollment.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if enr is None:
            raise ValueError("No active TOTP enrollment found for user.")
        if enr.failed_attempts >= max_attempts:
            raise ValueError("MFA verification rate limit exceeded; factor locked.")

        curr_step = (now_epoch if now_epoch is not None else int(time.time())) // 30
        if enr.last_used_timestep is not None and curr_step <= enr.last_used_timestep:
            raise ValueError("TOTP replay detected within the same timestep window.")

        expected = compute_totp_code(base32_secret, curr_step)
        if not hmac.compare_digest(code.strip(), expected):
            enr.failed_attempts += 1
            await db.flush()
            raise ValueError("Invalid TOTP code.")

        enr.last_used_timestep = curr_step
        enr.failed_attempts = 0
        await db.flush()
        return {"verified": True, "user_id": user_id, "mfa_assurance": "STRONG_TOTP"}
