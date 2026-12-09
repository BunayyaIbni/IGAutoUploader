#!/usr/bin/env python3
"""
Tahap 1 — Login Instagram manual + profil browser persisten.
Jalan:  venv/Scripts/python.exe login.py
Hasil:  profil browser di profiles/IG_<accountname>/ (sesi tersimpan otomatis)

Anti-deteksi: TANPA user_agent/timezone/locale palsu; profil persisten seperti
browser biasa; deteksi login via cookie `sessionid` (definitif).
"""
import argparse
import sys
import time
from pathlib import Path
from phantomwright.sync_api import sync_playwright

from account_store import get_account, profile_dir

# ===== KONFIG =====
IG_HOME = "https://www.instagram.com/"
LOGIN_TIMEOUT = 15 * 60                           # 15 menit


def has_session(context) -> bool:
    """Login valid hanya kalau cookie sessionid ada dan tidak kosong."""
    return any(
        c["name"] == "sessionid" and c.get("value")
        for c in context.cookies()
    )


def open_context(p):
    """Buka Chrome ASLI dengan profil persisten (sesi IG tersimpan di profil).

    channel='chrome' penting: Chromium Playwright sering di-flag IG, sehingga
    approval login di ponsel menggantung; Chrome asli biasanya lolos.
    """
    return p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        channel="chrome",
        headless=False,
        viewport={"width": 1280, "height": 800},   # sama dengan upload.py
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-infobars",
            "--disable-dev-shm-usage",
        ],
    )


def wait_login(context, page):
    """Poll sampai cookie sessionid muncul (login benar-benar selesai)."""
    print(f"   Menunggu login (maks {LOGIN_TIMEOUT // 60} menit)...")
    deadline = time.time() + LOGIN_TIMEOUT
    while time.time() < deadline:
        if has_session(context):
            return True
        page.wait_for_timeout(2000)
    return False


def main():
    parser = argparse.ArgumentParser(description="Login Instagram ke profil akun yang dipilih")
    parser.add_argument("--account", required=True, help="label akun dari accounts.json")
    args = parser.parse_args()
    account = get_account(args.account)
    if not account:
        print("❌ Akun tidak ditemukan di accounts.json")
        sys.exit(1)
    global ACCOUNTNAME, PROFILE_DIR
    ACCOUNTNAME = account["id"]
    PROFILE_DIR = profile_dir(ACCOUNTNAME)

    print(f"🔐 Akun: {ACCOUNTNAME} (@{account['username']})  |  profil: {PROFILE_DIR}")
    if PROFILE_DIR.exists():
        print("   Profil sudah ada — sesi sebelumnya dipakai ulang.")

    with sync_playwright() as p:
        context = open_context(p)
        page = context.pages[0] if context.pages else context.new_page()
        try:
            page.goto(IG_HOME, wait_until="domcontentloaded")
        except Exception:
            print("⚠️  Instagram belum selesai dibuka — cek koneksi, lalu sesi diperiksa dari cookie.")
        
        if not wait_login(context, page):
            print("❌ Timeout — login tidak selesai. Coba lagi / cek approval ponsel.")
            context.close()
            sys.exit(1)

        page.wait_for_timeout(2000)  # beri waktu cookie final ditulis
        print(f"✅ Login terdeteksi ({page.url}) — profil tersimpan, browser ditutup...")
        context.close()

    # Verifikasi cepat: buka ulang profil, harus sudah login
    print("\n🔄 Tes reuse profil...")
    with sync_playwright() as p:
        context = open_context(p)
        page = context.pages[0] if context.pages else context.new_page()
        try:
            page.goto(IG_HOME, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            page_loaded = True
        except Exception:
            page_loaded = False
            print("⚠️  Halaman reuse belum selesai dimuat karena koneksi timeout.")

        if has_session(context):
            if page_loaded and "/accounts/login" in page.url:
                print("⚠️  Cookie ada, tetapi Instagram menampilkan halaman login.")
                context.close()
                sys.exit(1)
            if page_loaded:
                print(f"✅ Reuse OK — sesi masih aktif ({page.url})")
            else:
                print("✅ Reuse OK — cookie sessionid tersimpan; halaman akan dicoba lagi saat upload.")
        else:
            print("⚠️  Reuse gagal — cookie sessionid tidak ditemukan.")
            context.close()
            sys.exit(1)
        context.close()


if __name__ == "__main__":
    main()