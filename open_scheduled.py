#!/usr/bin/env python3
"""Buka kalender scheduled Instagram dengan profil akun terpilih."""
import argparse
import time

from phantomwright.sync_api import sync_playwright

from account_store import get_account, profile_dir

SCHEDULED_URL = "https://www.instagram.com/scheduled_content/"
VIEWPORT = {"width": 1280, "height": 800}


def main():
    parser = argparse.ArgumentParser(description="Buka scheduled content Instagram")
    parser.add_argument("--account", required=True, help="label akun dari accounts.json")
    args = parser.parse_args()
    account = get_account(args.account)
    if not account:
        raise SystemExit("Akun tidak ditemukan di accounts.json")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir(account["id"])),
            channel="chrome",
            headless=False,
            viewport=VIEWPORT,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        print(f"🌐 Membuka scheduled content untuk @{account['username']}", flush=True)
        try:
            page.goto(SCHEDULED_URL, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            print("⚠️  Halaman belum selesai dimuat; browser tetap dibuka untuk dicoba manual.", flush=True)
        try:
            while context.pages:
                time.sleep(1)
        finally:
            context.close()


if __name__ == "__main__":
    main()
