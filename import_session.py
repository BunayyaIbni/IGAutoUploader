#!/usr/bin/env python3
"""
Plan B — Impor sesi Instagram dari browser pribadi (tanpa login ulang).

Langkah:
1. Buka Chrome/Edge pribadi → https://www.instagram.com (pastikan sudah login)
2. F12 → tab Application → Cookies → https://www.instagram.com
3. Cari baris `sessionid` → copy kolom Value
4. Simpan ke file D:\\IGAutoUploader\\session.txt (satu baris saja)
5. Jalankan:  venv/Scripts/python.exe import_session.py

Script menaruh sessionid ke profil Chrome otomasi, verifikasi login,
lalu MENGHAPUS session.txt (jangan simpan kredensial di disk).
"""
import argparse
import sys
from pathlib import Path
from phantomwright.sync_api import sync_playwright

from account_store import get_account, profile_dir

IG_HOME = "https://www.instagram.com/"


def has_session(context) -> bool:
    return any(
        c["name"] == "sessionid" and c.get("value")
        for c in context.cookies()
    )


def main():
    parser = argparse.ArgumentParser(description="Impor sessionid sekali pakai ke profil akun")
    parser.add_argument("--account", required=True, help="label akun dari accounts.json")
    parser.add_argument("--session-stdin", action="store_true",
                        help="baca sessionid dari stdin, tanpa membuat session.txt")
    args = parser.parse_args()
    account = get_account(args.account)
    if not account:
        print("❌ Akun tidak ditemukan di accounts.json")
        sys.exit(1)

    if args.session_stdin:
        sessionid = sys.stdin.read().strip().strip('"')
    else:
        session_file = Path("session.txt")
        if not session_file.exists():
            print(f"❌ File {session_file} tidak ada. Gunakan --session-stdin untuk dashboard.")
            sys.exit(1)
        sessionid = session_file.read_text(encoding="utf-8").strip().strip('"')
    if not sessionid or any(ch.isspace() for ch in sessionid):
        print("❌ sessionid kosong atau berisi spasi/baris baru.")
        sys.exit(1)
    print(f"📋 sessionid terbaca ({len(sessionid)} karakter)")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir(account["id"])),
            channel="chrome",
            headless=False,
            viewport={"width": 1280, "height": 800},
            args=["--disable-blink-features=AutomationControlled"],
        )
        context.add_cookies([{
            "name": "sessionid",
            "value": sessionid,
            "domain": ".instagram.com",
            "path": "/",
            "secure": True,
            "httpOnly": True,
            "sameSite": "Lax",
        }])

        page = context.pages[0] if context.pages else context.new_page()
        page.goto(IG_HOME, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)

        final_url = page.url
        ok = has_session(context) and "/accounts/login" not in final_url
        context.close()
        if ok:
            print(f"✅ Sesi valid — sudah login ({final_url})")
            if not args.session_stdin:
                Path("session.txt").unlink(missing_ok=True)
                print("🗑️  session.txt dihapus")
        else:
            print(f"⚠️  Sesi tidak diterima ({page.url}) — sessionid mungkin salah/kedaluwarsa")
            sys.exit(1)


if __name__ == "__main__":
    main()