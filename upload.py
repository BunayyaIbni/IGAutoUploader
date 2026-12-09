#!/usr/bin/env python3
"""
Tahap 2+3 — Upload langsung atau jadwal ke Instagram.

Jalan:
  venv/Scripts/python.exe upload.py <file> [<file2> ...] ["<caption>"] [--schedule "YYYY-MM-DD HH:MM"]

Contoh:
  venv/Scripts/python.exe upload.py test.mp4 "caption"
  venv/Scripts/python.exe upload.py foto1.jpg foto2.jpg video.mp4 "caption carousel"
  venv/Scripts/python.exe upload.py test.mp4 "caption" --schedule "2026-12-02 14:30"

Validasi: jadwal minimal 20 menit dari sekarang (WIB).
"""
import argparse
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from phantomwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from account_store import get_account, profile_dir

WIB = timezone(timedelta(hours=7))
VIEWPORT = {"width": 1280, "height": 800}   # dikunci: klik berbasis koordinat viewport, layout harus tetap
ACCOUNTNAME = "contoh_akun"
PROFILE_DIR = Path(f"profiles/IG_{ACCOUNTNAME}")
USERNAME = "contoh.username"     # akun tujuan (profil milik sendiri)
PROFILE_URL = f"https://www.instagram.com/{USERNAME}/"
IG_HOME = "https://www.instagram.com/"

NEXT = re.compile(r"^(next|berikutnya)$", re.I)
SHARE = re.compile(r"^(share|bagikan)$", re.I)
SCHEDULE_BTN = re.compile(r"^(schedule|jadwalkan)$", re.I)
CAPTION = 'div[contenteditable="true"][aria-label*="caption" i], textarea[aria-label*="caption" i]'


def now():
    return datetime.now(WIB)


def post_count(page) -> int:
    """Jumlah post dari header profil — sinyal platform, bukan print script."""
    page.goto(PROFILE_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    m = re.search(r"(\d+)\s+(posts?|postingan)", page.locator("header").inner_text(), re.I)
    return int(m.group(1)) if m else -1


def _ratio_toggle(page):
    """Tombol ikon rasio di pojok kiri bawah dialog Crop (koordinat harus dihitung ulang tiap kali)."""
    return page.evaluate("""() => {
        const dlg = [...document.querySelectorAll('[role="dialog"]')].find(d => d.offsetParent !== null);
        if (!dlg) return null;
        const dr = dlg.getBoundingClientRect();
        const cands = [...dlg.querySelectorAll('[role="button"], button')].filter(e => {
            const r = e.getBoundingClientRect();
            return r.width > 0 && r.height > 0 && (e.innerText || '').trim() === '' && r.y > dr.bottom - 80;
        }).map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y}; })
          .sort((a, b) => a.x - b.x);
        return cands[0] || null;
    }""")


def _next_slide(page):
    """Klik panah kanan di dalam area crop untuk pindah slide carousel."""
    arrow = page.evaluate("""() => {
        const dlg = [...document.querySelectorAll('[role="dialog"]')].find(d => d.offsetParent !== null);
        if (!dlg) return null;
        const dr = dlg.getBoundingClientRect();
        const el = [...dlg.querySelectorAll('button, [role="button"]')].find(e => {
            const r = e.getBoundingClientRect();
            return r.width > 0 && r.height > 0 && (e.innerText || '').trim() === ''
                   && r.x > dr.right - 60 && r.y > 200 && r.y < 500;
        });
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2};
    }""")
    if not arrow:
        return False
    page.mouse.click(arrow["x"], arrow["y"])
    page.wait_for_timeout(1500)
    return True


def set_crop(page, ratio="Original"):
    """Set rasio crop untuk SEMUA slide (default IG 1:1; tiap slide punya frame sendiri).

    Opsi yang disediakan IG: Original / 1:1 / 9:16 / 16:9 (9:16 tidak selalu ada untuk foto).
    Kalau rasio yang diminta tidak tersedia, jatuh ke Original.
    """
    applied = []
    for _ in range(10):
        toggle = _ratio_toggle(page)
        if not toggle:
            print("ℹ️  Tombol rasio crop tidak ditemukan — pakai default IG")
            break
        page.mouse.click(toggle["x"] + 16, toggle["y"] + 16)
        page.wait_for_timeout(1200)

        pick = page.evaluate("""(want) => {
            const btns = [...document.querySelectorAll('[role="button"]')].filter(e => {
                const r = e.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && /^(Original|1:1|9:16|16:9|4:5)$/.test((e.innerText||'').trim());
            });
            const label = (el) => (el.innerText||'').trim();
            const el = btns.find(e => label(e).toLowerCase() === want.toLowerCase())
                    || btns.find(e => label(e).toLowerCase() === 'original');
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2, label: label(el)};
        }""", ratio)
        if not pick:
            print("ℹ️  Opsi rasio tidak muncul — pakai default IG")
            break
        if pick["label"] not in applied:
            applied.append(pick["label"])
            if pick["label"].lower() != ratio.lower():
                print(f"⚠️  Rasio '{ratio}' tidak tersedia untuk slide ini — dipakai '{pick['label']}'")
        page.mouse.click(pick["x"], pick["y"])
        page.wait_for_timeout(1000)

        # Tutup menu. Shortcut: posisi toggle dihitung ulang setelah menu terbuka
        # (layout bergeser), dan klik kedua masih bisa kena tombol Back → dialog Discard.
        toggle = _ratio_toggle(page)
        if toggle:
            page.mouse.click(toggle["x"] + 16, toggle["y"] + 16)
            page.wait_for_timeout(800)

        try:   # pengaman: dialog "Discard post?" dari klik yang meleset
            page.get_by_role("button", name=re.compile(r"^cancel$|^batal$", re.I)).first.click(timeout=1500)
            print("⚠️  Dialog Discard muncul — dibatalkan")
        except PWTimeout:
            pass

        if not _next_slide(page):
            break
    print(f"✂️  Crop rasio: {', '.join(applied) or 'default IG'} (semua slide)")


def set_schedule(page, target: datetime):
    """Aktifkan toggle Schedule content, isi tanggal & jam (WIB), lalu validasi."""
    # Toggle
    page.evaluate("""() => {
        const inputs = [...document.querySelectorAll('input[role="switch"]')];
        const t = inputs.find(i => { let e = i; for (let k=0;k<6&&e;k++){ if (/Schedule content/i.test(e.innerText||'')) return true; e = e.parentElement; } return false; });
        if (t && !t.checked) t.click();
    }""")
    page.wait_for_timeout(1500)

    # Tanggal: buka kalender, navigasi bulan, klik hari, lalu cek hasilnya
    if target.date() != now().date():
        page.evaluate("""() => {
            const b = [...document.querySelectorAll('[role="button"]')].find(e => /^[A-Z][a-z]{2}, [A-Z][a-z]{2} \\d{1,2}, \\d{4}$/.test((e.innerText||'').trim()));
            b?.click();
        }""")
        page.wait_for_timeout(1500)

        for _ in range(36):
            hdr = page.evaluate("""() => [...document.querySelectorAll('*')]
                .filter(e => e.children.length === 0 && /^[A-Z][a-z]+ \\d{4}$/.test((e.textContent||'').trim()))
                .map(e => e.textContent.trim())[0] || ''""")
            if not hdr:
                break
            try:
                cur = datetime.strptime(hdr, "%B %Y")
            except ValueError:
                break
            if (cur.year, cur.month) == (target.year, target.month):
                break
            arrow = "Next month" if (target.year, target.month) > (cur.year, cur.month) else "Previous month"
            btn = page.locator(f'button[aria-label="{arrow}"]:visible').first
            disabled = page.evaluate("""(sel) => {
                const el = document.querySelector(sel);
                return el ? el.disabled : true;
            }""", f'button[aria-label="{arrow}"]')
            if disabled:
                print(f"❌ Kalender tidak bisa navigasi ke {target.strftime('%B %Y')} (tombol {arrow} dinonaktifkan oleh Instagram)")
                sys.exit(1)
            try:
                btn.click(timeout=5000)
            except PWTimeout:
                print(f"❌ Tidak bisa navigasi kalender ke {target.strftime('%B %Y')}")
                sys.exit(1)
            page.wait_for_timeout(700)

        idx = page.evaluate("""(day) => {
            const cells = [...document.querySelectorAll('button[role="gridcell"]')]
                .filter(e => e.offsetParent !== null);
            return cells.findIndex(e => (e.innerText || '').trim() === String(day));
        }""", target.day)
        if idx < 0:
            print(f"❌ Tanggal {target.day} tidak ditemukan di kalender")
            sys.exit(1)
        page.locator('button[role="gridcell"]:visible').nth(idx).click()
        page.wait_for_timeout(900)

        # Validasi: teks tanggal harus sesuai target
        want = f"{target.strftime('%a')}, {target.strftime('%b')} {target.day}, {target.year}"
        got = page.evaluate("""() => [...document.querySelectorAll('[role="button"]')]
            .filter(e => e.offsetParent !== null)
            .map(e => (e.innerText||'').trim())
            .find(t => /^[A-Z][a-z]{2}, [A-Z][a-z]{2} \\d{1,2}, \\d{4}$/.test(t)) || ''""")
        if got != want:
            print(f"❌ Tanggal tidak sesuai: diharapkan '{want}', terbaca '{got}'")
            sys.exit(1)

    # Jam (spinbutton 12-jam)
    hour = target.strftime("%I").lstrip("0")
    minute = target.strftime("%M")
    ampm = target.strftime("%p")
    for label, val in (("Hours", hour), ("Minutes", minute), ("AM PM", ampm)):
        inp = page.locator(f'input[aria-label="{label}"]').first
        inp.click()
        page.keyboard.press("Control+a")
        page.keyboard.type(val)
        page.wait_for_timeout(600)
    print(f"📅 Jadwal diatur: {target.strftime('%Y-%m-%d %I:%M %p')} WIB")


def main():
    parser = argparse.ArgumentParser(description="Upload atau jadwalkan reel Instagram")
    parser.add_argument("paths", nargs="+", help="satu atau beberapa file (carousel); caption di akhir")
    parser.add_argument("--schedule", metavar="TIME", help='format "YYYY-MM-DD HH:MM" (WIB)')
    parser.add_argument("--ratio", default="Original",
                        choices=["Original", "1:1", "9:16", "16:9", "4:5"],
                        help="rasio crop per slide (default Original; 3:4 tidak tersedia di IG)")
    parser.add_argument("--account", default="contoh_akun",
                        help="label akun dari accounts.json (default: contoh_akun)")
    parser.add_argument("--headless", action="store_true",
                        help="jalankan Chrome tanpa jendela (default: jendela terlihat)")
    args = parser.parse_args()

    account = get_account(args.account)
    if account:
        global ACCOUNTNAME, PROFILE_DIR, USERNAME, PROFILE_URL
        ACCOUNTNAME = account["id"]
        PROFILE_DIR = profile_dir(ACCOUNTNAME)
        USERNAME = account["username"]
        PROFILE_URL = f"https://www.instagram.com/{USERNAME}/"
    elif args.account != "contoh_akun":
        print(f"❌ Akun tidak ditemukan di accounts.json: {args.account}")
        sys.exit(1)

    # Argumen terakhir bukan file → caption. Cara ini menjaga command lama tetap jalan.
    # Caption diambil apa adanya; hanya file yang di-resolve (kalau tidak, caption jadi path absolut).
    raw = [Path(x) for x in args.paths]
    caption = ""
    if not raw[-1].is_file():
        caption = args.paths[-1]
        raw = raw[:-1]
    files = [p.resolve() for p in raw]
    if not files:
        print("❌ File media tidak diberikan")
        sys.exit(1)
    for f in files:
        if not f.is_file():
            print(f"❌ File tidak ada: {f}")
            sys.exit(1)

    sched = None
    if args.schedule:
        sched = datetime.strptime(args.schedule, "%Y-%m-%d %H:%M").replace(tzinfo=WIB)
        if (sched - now()).total_seconds() < 22 * 60:
            print("❌ Jadwal harus minimal 20 menit dari sekarang (WIB) — beri jeda 22 menit agar aman")
            sys.exit(1)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            channel="chrome",
            headless=args.headless,
            viewport=VIEWPORT,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        before = post_count(page) if not sched else -1
        if not sched:
            print(f"📊 Post sebelum upload: {before}")
        page.goto(IG_HOME, wait_until="domcontentloaded")

        # Popup notifikasi
        try:
            page.get_by_role("button", name=re.compile(r"^(not now|nanti|nanti saja|bukan sekarang)$", re.I)).first.click(timeout=5000)
            print("🔕 Popup notifikasi ditutup")
        except PWTimeout:
            pass

        # Create
        page.locator('a:has(svg[aria-label="New post"])').first.click()
        inp = page.locator('input[type="file"]').first
        if len(files) == 1:
            inp.set_input_files(str(files[0]))
        else:
            inp.set_input_files([str(f) for f in files])
        print(f"📤 Media dikirim ({len(files)} file)")

        try:
            page.get_by_role("button", name="OK", exact=True).first.click(timeout=5000)
            print("ℹ️  Dialog pemberitahuan Reels ditutup")
        except PWTimeout:
            pass

        set_crop(page, args.ratio)

        for step in (1, 2):
            btn = page.locator('[role="dialog"] [role="button"]:visible').filter(has_text=NEXT).first
            btn.wait_for(state="visible", timeout=120000)
            btn.click()
            print(f"➡️  Next {step}")

        if caption:
            box = page.locator(CAPTION + ":visible").first
            box.wait_for(state="visible", timeout=60000)
            box.click()
            page.keyboard.insert_text(caption)
            print(f"📝 Caption diisi ({len(caption)} karakter)")

        if sched:
            set_schedule(page, sched)
            page.locator('[role="dialog"] [role="button"]:visible').filter(has_text=SCHEDULE_BTN).first.click()
            print("🚀 Schedule diklik — menunggu konfirmasi...")

            def dialog_text():
                return page.evaluate("""() => [...document.querySelectorAll('[role="dialog"]')].filter(d => d.offsetParent !== null).map(d => d.innerText).join(' | ')""")

            ok = False
            deadline = time.time() + 180
            while time.time() < deadline:
                txt = dialog_text()
                if re.search(r"has been scheduled|telah dijadwalkan|scheduled reel", txt, re.I):
                    ok = True
                    break
                if re.search(r"20 minutes|20 menit|too soon|terlalu cepat|at least", txt, re.I):
                    print(f"❌ IG menolak jadwal: {txt[:200]}")
                    sys.exit(1)
                page.wait_for_timeout(3000)
            if not ok:
                print("⚠️  Tidak ada konfirmasi jadwal dari IG — cek manual")
                sys.exit(1)
            print("✅ IG mengonfirmasi: reel dijadwalkan")

            try:
                page.get_by_role("button", name=re.compile(r"^(done|selesai)$", re.I)).first.click(timeout=5000)
            except PWTimeout:
                pass

            # Verifikasi platform: jam jadwal muncul di halaman Scheduled content
            page.goto("https://www.instagram.com/scheduled_content/", wait_until="domcontentloaded")
            page.wait_for_timeout(7000)
            body = page.evaluate("() => document.body.innerText")
            jam = f"{sched.strftime('%I').lstrip('0')}:{sched.strftime('%M')} {sched.strftime('%p')}"
            if jam in body and (not caption or caption in body):
                print(f"✅ Terverifikasi di Scheduled content: {jam}")
            else:
                print(f"⚠️  Jadwal belum terlihat di /scheduled_content/ (cari {jam}) — cek manual")
                sys.exit(1)
        else:
            page.locator('[role="dialog"] [role="button"]:visible').filter(has_text=SHARE).first.click()
            print("🚀 Share diklik — menunggu Instagram menyelesaikan upload...")

            def dialog_text():
                return page.evaluate("""() => [...document.querySelectorAll('[role="dialog"]')].filter(d => d.offsetParent !== null).map(d => d.innerText).join(' | ')""")

            shared = False
            deadline = time.time() + 300
            while time.time() < deadline:
                txt = dialog_text()
                if re.search(r"has been shared|telah dibagikan|shared reel", txt, re.I) or not re.search(r"sharing|crop|bagikan|berbagi", txt, re.I):
                    shared = True
                    break
                page.wait_for_timeout(3000)
            if not shared:
                print("⚠️ Share tidak selesai dalam 5 menit — cek manual")
                sys.exit(1)
            print("✅ IG mengonfirmasi: reel terbagi")

            try:
                page.get_by_role("button", name=re.compile(r"^(done|selesai)$", re.I)).first.click(timeout=5000)
            except PWTimeout:
                pass

            # Verifikasi platform: jumlah post di profil bertambah
            for _ in range(12):
                after = post_count(page)
                if after > before:
                    print(f"✅ Terverifikasi: post {before} → {after}")
                    break
                page.wait_for_timeout(10000)
            else:
                print("⚠️  Post belum terlihat di profil — cek manual")
                sys.exit(1)
        context.close()


if __name__ == "__main__":
    try:
        main()
    except PWTimeout as e:
        print(f"❌ Gagal (timeout): {str(e).splitlines()[0]}")
        sys.exit(1)