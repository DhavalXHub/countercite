"""Who is asking, and may they? The API checks this itself; it never trusts the web app."""

import base64
import hashlib
import hmac
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import unquote

import psycopg
from fastapi import HTTPException, Request

COOKIE = "better-auth.session_token"


@dataclass(frozen=True)
class Settings:
    auth_secret: str = ""
    origin: str = "http://localhost:3000"
    admin_github_id: str = ""
    ip_salt: str = ""
    guest_limit: int = 3
    user_limit: int = 15
    global_limit: int = 80

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ.get
        secret, salt = env("BETTER_AUTH_SECRET", ""), env("IP_HASH_SALT", "")
        if len(secret) < 32 or len(salt) < 16:
            raise RuntimeError("BETTER_AUTH_SECRET (32+) and IP_HASH_SALT (16+) must be set")
        return cls(
            auth_secret=secret,
            origin=env("BETTER_AUTH_URL", "http://localhost:3000").rstrip("/"),
            admin_github_id=env("ADMIN_GITHUB_ID", ""),
            ip_salt=salt,
            guest_limit=int(env("LIMIT_GUEST_PER_DAY", "3")),
            user_limit=int(env("LIMIT_USER_PER_DAY", "15")),
            global_limit=int(env("LIMIT_GLOBAL_PER_DAY", "80")),
        )


@dataclass(frozen=True)
class Viewer:
    user_id: str | None
    name: str
    is_admin: bool
    ip_hash: str

    @property
    def subject(self) -> str:
        return f"user:{self.user_id}" if self.user_id else f"ip:{self.ip_hash}"

    @property
    def role(self) -> str:
        return "admin" if self.is_admin else "user" if self.user_id else "guest"


def sign(token: str, secret: str) -> str:
    digest = hmac.new(secret.encode(), token.encode(), hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def _session_token(request: Request, secret: str) -> str | None:
    raw = request.cookies.get(f"__Secure-{COOKIE}") or request.cookies.get(COOKIE)
    if not raw or not secret:
        return None
    token, _, signature = unquote(raw).rpartition(".")
    if not token or not hmac.compare_digest(signature.encode(), sign(token, secret).encode()):
        return None
    return token


def identify(conn, request: Request, settings: Settings) -> Viewer:
    forwarded = request.headers.get("x-real-ip") or (
        request.client.host if request.client else "unknown"
    )
    ip_hash = hmac.new(settings.ip_salt.encode(), forwarded.encode(), hashlib.sha256).hexdigest()
    guest = Viewer(None, "", False, ip_hash)
    token = _session_token(request, settings.auth_secret)
    if token is None:
        return guest
    row = conn.execute(
        """select u.id, u.name, s."expiresAt",
                  exists (select 1 from account a where a."userId" = u.id
                          and a."providerId" = 'github' and a."accountId" = %s)
           from session s join "user" u on u.id = s."userId" where s.token = %s""",
        [settings.admin_github_id or None, token],
    ).fetchone()
    if row is None or row[2] <= datetime.now(UTC):
        return guest
    return Viewer(row[0], row[1], row[3], ip_hash)


def require_same_origin(request: Request, settings: Settings) -> None:
    """CSRF defence for every state-changing request (the cookie is also SameSite)."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("origin", "").rstrip("/") != settings.origin:
            raise HTTPException(403, "Request came from another site.")


def require_user(viewer: Viewer) -> Viewer:
    if not viewer.user_id:
        raise HTTPException(401, "Sign in to do this.")
    return viewer


def require_admin(viewer: Viewer) -> Viewer:
    require_user(viewer)
    if not viewer.is_admin:
        raise HTTPException(403, "Only the site owner can do this.")
    return viewer


def take(conn, subject: str, limit: int) -> bool:
    """Count one use for today, atomically. False once the limit is reached."""
    if limit <= 0:
        return False
    row = conn.execute(
        """insert into usage (subject, day, count) values (%s, current_date, 1)
           on conflict (subject, day) do update set count = usage.count + 1
           where usage.count < %s returning count""",
        [subject, limit],
    ).fetchone()
    return row is not None


def spend_llm_quota(conn, viewer: Viewer, settings: Settings) -> str | None:
    """Reserve one live AI answer. Returns why not, or None when it may go ahead."""
    live = conn.execute("select value from settings where key = 'live_ai'").fetchone()
    if live and live[0] == "off":
        return "Live AI is switched off for now. Saved examples still work."
    mine = settings.user_limit if viewer.user_id else settings.guest_limit
    reason = None
    with conn.transaction() as transaction:
        if not take(conn, viewer.subject, mine):
            reason = "You have used today's live questions. Saved examples still work."
        elif not take(conn, "global", settings.global_limit):
            reason = "The site's free daily AI quota is used up. Saved examples still work."
            raise psycopg.Rollback(transaction)  # give the visitor their question back
    return reason
