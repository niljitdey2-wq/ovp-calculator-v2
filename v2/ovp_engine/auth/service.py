"""Login verification against the v2 Credentials sheet.

Replaces verify_login/get_user_by_email. get_user_by_email is NOT ported: confirmed dead in the
old engine (never called internally) and not referenced by OVP GUI.py either.

DELIBERATE, EXPLICIT REVERSION (not an oversight): this was originally written as a bcrypt
hash-and-compare against a `password_hash` column, matching SHEET_SCHEMA_V2.md's stated design.
The live v2 Credentials sheet was populated with the OLD schema's plaintext `Email`/`Password`
columns instead, and the user explicitly decided (informed of the risk -- the Apps Script
deployment is "Anyone"-accessible, so `?sheet=Credentials` is readable by anyone with the URL,
which is hardcoded in v2\\OVP GUI.py) to keep plaintext comparison for now rather than migrate to
hashes, on the grounds that this data has no other gating and isn't a priority to secure yet.
Column lookup is case-insensitive/alias-tolerant (mirrors the old engine's verify_login) since the
live sheet uses `Email`/`Password`, not the lowercase `email`/`password_hash` the schema doc
specifies.
"""
from typing import Optional

from ..core.parsing import clean_str
from ..data.source import DataSource
from ..data import tables

_EMAIL_KEYS = ("email", "email id", "emailid", "e-mail", "username")
_PASSWORD_KEYS = ("password", "password_hash", "pass", "pwd", "passwd", "secret")


class AuthError(RuntimeError):
    """Raised when the Credentials sheet itself is malformed (not a login failure)."""


def _find_key(row: dict, candidates) -> Optional[str]:
    keys_lower = {str(k).strip().lower(): k for k in row.keys()}
    for cand in candidates:
        if cand in keys_lower:
            return keys_lower[cand]
    return None


def verify_login(source: DataSource, email: str, password: str) -> Optional[dict]:
    """Returns the matched credentials row on success, None on failure (unknown email or bad
    password) -- callers distinguish "no such function" errors (AuthError) from "wrong
    email/password" (None) same as the old (bool, row) return shape's two failure modes.

    Plaintext comparison, by explicit decision -- see module docstring."""
    rows = source.get_rows(tables.CREDENTIALS)
    entered_email = (email or "").strip().lower()
    entered_pass = (password or "").strip()

    for row in rows:
        email_key = _find_key(row, _EMAIL_KEYS)
        pass_key = _find_key(row, _PASSWORD_KEYS)
        if not email_key or not pass_key:
            continue
        sheet_email = clean_str(row.get(email_key)).lower()
        if sheet_email != entered_email:
            continue
        sheet_pass = clean_str(row.get(pass_key))
        if sheet_pass and sheet_pass == entered_pass:
            return row
    return None
