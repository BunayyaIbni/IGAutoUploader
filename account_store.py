"""Daftar akun Instagram lokal; tidak menyimpan password atau cookie."""
import json
import os
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACCOUNTS_FILE = HERE / "accounts.json"
PROFILES_DIR = HERE / "profiles"
_ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


def _validate(account_id: str) -> str:
    if not isinstance(account_id, str) or not _ID.fullmatch(account_id):
        raise ValueError("Label akun hanya boleh berisi huruf, angka, _ atau - (maksimal 40 karakter).")
    return account_id


def load_accounts() -> list[dict]:
    if not ACCOUNTS_FILE.exists():
        return []
    data = json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("accounts.json harus berisi daftar akun.")
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        account_id = _validate(item.get("id", ""))
        username = str(item.get("username", "")).strip().lstrip("@").strip()
        if username:
            out.append({"id": account_id, "username": username})
    return out


def save_accounts(accounts: list[dict]) -> None:
    ACCOUNTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = ACCOUNTS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(accounts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, ACCOUNTS_FILE)


def get_account(account_id: str) -> dict | None:
    return next((a for a in load_accounts() if a["id"] == account_id), None)


def profile_dir(account_id: str) -> Path:
    return PROFILES_DIR / f"IG_{_validate(account_id)}"


def has_profile(account_id: str) -> bool:
    """True hanya kalau cookie sessionid Instagram benar-benar ada di DB Chrome (login selesai)."""
    db = profile_dir(account_id) / "Default" / "Network" / "Cookies"
    if not db.exists():
        return False
    query = "SELECT 1 FROM cookies WHERE name='sessionid' AND host_key LIKE '%instagram.com%' LIMIT 1"
    try:
        return _query_cookies(db, query)
    except sqlite3.OperationalError:
        # Chrome sedang memegang DB (mis. kalender Instagram dibuka) -> baca salinannya.
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "Cookies"
            for suffix in ("", "-wal", "-shm"):
                src = db.with_name(db.name + suffix)
                if src.exists():
                    shutil.copy2(src, copy.with_name(copy.name + suffix))
            try:
                return _query_cookies(copy, query)
            except sqlite3.Error:
                return False
    except sqlite3.Error:
        return False


def _query_cookies(db: Path, query: str) -> bool:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return con.execute(query).fetchone() is not None
    finally:
        con.close()
