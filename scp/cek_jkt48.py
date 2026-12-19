import json
import logging
import os
import random
import time
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

# Konfigurasi Logging (simpan ke file & tampilkan di terminal)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("scraper.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

FILE_RIWAYAT = "riwayat_exclusive.json"
MAX_RETRY = 3

KATEGORI_MAP = {
    "1": ("DIGITAL_PHOTOBOOK", "JKT48 Digital Photobook"),
    "2": ("PHOTOCARD", "Photocard"),
    "3": ("TWO_SHOT", "2-Shot"),
}


def muat_riwayat():
    if os.path.exists(FILE_RIWAYAT):
        try:
            with open(FILE_RIWAYAT, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            logging.error(f"File {FILE_RIWAYAT} rusak, membuat riwayat baru: {e}")
    return {}


def simpan_riwayat(riwayat):
    with open(FILE_RIWAYAT, "w", encoding="utf-8") as f:
        json.dump(riwayat, f, indent=2, ensure_ascii=False)


def jeda_acak(min_detik=2.0, max_detik=5.0, alasan=""):
    durasi = random.uniform(min_detik, max_detik)
    if alasan:
        logging.info(f"Jeda {durasi:.1f} detik ({alasan})...")
    time.sleep(durasi)


def ambil_detail_produk(page, kode):
    """Mengambil detail harga, periode, dan member yang kuotanya masih tersedia."""
    url_halaman = f"https://jkt48.com/purchase/exclusive?code={kode}"
    url_target = f"/api/v1/exclusives/{kode}?lang=id"
    data_detail = None

    def tangkap_detail(response):
        nonlocal data_detail
        if url_target in response.url and response.status == 200:
            try:
                payload = response.json()
                if isinstance(payload.get("data"), dict):
                    data_detail = payload["data"]
            except Exception as e:
                logging.warning(f"Gagal mem-parsing JSON detail {kode}: {e}")

    page.on("response", tangkap_detail)

    for percobaan in range(1, MAX_RETRY + 1):
        try:
            logging.info(f"Mengambil detail {kode} (percobaan {percobaan}/{MAX_RETRY})...")
            page.goto(url_halaman, wait_until="domcontentloaded", timeout=45000)

            for _ in range(15):
                if data_detail:
                    break
                page.wait_for_timeout(1000)

            if data_detail:
                break
            logging.warning(f"API detail {kode} belum tertangkap pada percobaan {percobaan}.")

        except PlaywrightTimeout:
            logging.warning(f"Timeout saat memuat detail {kode} (percobaan {percobaan}).")
        except Exception as e:
            logging.error(f"Error tak terduga saat memuat detail {kode}: {e}")

        if percobaan < MAX_RETRY:
            jeda_acak(3 * percobaan, 6 * percobaan, alasan="retry detail")

    page.remove_listener("response", tangkap_detail)

    if not data_detail:
        logging.error(f"Gagal mengambil detail untuk {kode}.")
        return

    print(f"\n=== DETAIL {kode} ===")
    print(f"Judul    : {data_detail.get('title')}")
    print(f"Kategori : {data_detail.get('category')}")
    print(f"Harga    : Rp{data_detail.get('default_price', 0):,}")

    print("\nPeriode Pembelian:")
    for p_beli in data_detail.get("sales_period", []):
        print(f"  - {p_beli['label']}: {p_beli['start_date']} s/d {p_beli['end_date']}")

    # Tampilkan daftar member yang belum sold out (quota_available == True)
    sesi_list = data_detail.get("session", [])
    if sesi_list:
        print("\nMember dengan kuota TERSEDIA (belum sold out):")
        ada_tersedia = False
        for sesi in sesi_list:
            tersedia = [
                d["jkt48_member_name"]
                for d in sesi.get("session_detail", [])
                if d.get("quota_available")
            ]
            if tersedia:
                ada_tersedia = True
                print(
                    f"  - {sesi['date']} | {sesi['label']} "
                    f"({sesi['start_time']}-{sesi['end_time']}): {', '.join(tersedia)}"
                )
        if not ada_tersedia:
            print("  - Semua kuota sudah habis / sold out.")


def cek_kategori(page, kode_kategori, nama_tampilan):
    url_katalog = f"https://jkt48.com/what-are-exclusive/all?category={kode_kategori}"
    data_json = None

    def tangkap_json(response):
        nonlocal data_json
        if "/api/v1/exclusives" in response.url and "lang=id" in response.url:
            if response.status == 200 and "EX" not in response.url.split("/")[-1].split("?")[0]:
                try:
                    data_json = response.json()
                except Exception as e:
                    logging.warning(f"Gagal mem-parsing JSON dari {response.url}: {e}")

    page.on("response", tangkap_json)

    for percobaan in range(1, MAX_RETRY + 1):
        try:
            logging.info(f"Membuka {nama_tampilan} (percobaan {percobaan}/{MAX_RETRY})...")
            page.goto(url_katalog, wait_until="domcontentloaded", timeout=45000)

            for _ in range(15):
                if data_json:
                    break
                page.wait_for_timeout(1000)

            if data_json:
                break
            logging.warning(f"API JSON belum tertangkap pada percobaan {percobaan}.")

        except PlaywrightTimeout:
            logging.warning(f"Timeout saat memuat {nama_tampilan} (percobaan {percobaan}).")
        except Exception as e:
            logging.error(f"Error tak terduga saat memuat {nama_tampilan}: {e}")

        if percobaan < MAX_RETRY:
            jeda_acak(3 * percobaan, 6 * percobaan, alasan="retry")

    page.remove_listener("response", tangkap_json)

    if not data_json or "data" not in data_json:
        logging.error(f"Gagal mendapatkan data untuk {nama_tampilan} setelah {MAX_RETRY} percobaan.")
        return

    items = data_json["data"]
    if isinstance(items, dict):
        items = items.get("items", items.get("data", []))

    daftar_kat = [
        item for item in items
        if isinstance(item, dict) and item.get("category") == kode_kategori
    ]

    riwayat = muat_riwayat()
    produk_baru = []
    waktu_cek = datetime.now().strftime("%Y-%m-%d %H:%M")

    for item in daftar_kat:
        kode = item.get("code")
        judul = item.get("title", "")
        if kode and kode not in riwayat:
            info = {
                "kode": kode,
                "kategori": kode_kategori,
                "judul": judul,
                "url": f"https://jkt48.com/purchase/exclusive?code={kode}",
                "ditemukan_pada": waktu_cek,
            }
            produk_baru.append(info)
            riwayat[kode] = info

    simpan_riwayat(riwayat)

    print(f"\n=== HASIL: {nama_tampilan} ===")
    if produk_baru:
        logging.info(f"Ditemukan {len(produk_baru)} rilis BARU di {nama_tampilan}.")
        for p_baru in produk_baru:
            print(f"  [BARU] [{p_baru['kode']}] {p_baru['judul']} -> {p_baru['url']}")
    else:
        print("  Tidak ada rilis baru sejak pengecekan terakhir.")

    # Selalu tampilkan 3 item terbaru sebagai referensi & agar mudah memilih kode
    print("\n  📌 Daftar Terbaru di Katalog:")
    for i, item in enumerate(daftar_kat[:3], start=1):
        kode = item.get("code")
        judul = item.get("title", "")
        tgl_catat = riwayat.get(kode, {}).get("ditemukan_pada", "-")
        print(f"  {i}. [{kode}] {judul} (tercatat: {tgl_catat})")


def jalankan():
    print("=== CEK JKT48 EXCLUSIVE ===")
    print("1. JKT48 Digital Photobook")
    print("2. Photocard")
    print("3. 2-Shot")
    print("4. Cek semua kategori")

    pilihan = input("\nPilih menu (1/2/3/4): ").strip()

    if pilihan in KATEGORI_MAP:
        target = [KATEGORI_MAP[pilihan]]
    elif pilihan == "4":
        target = list(KATEGORI_MAP.values())
    else:
        print("Pilihan tidak valid.")
        return

    with sync_playwright() as p:
        context = None
        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir="./profil_chrome",
                channel="chrome",
                headless=False,
                args=["--disable-blink-features=AutomationControlled"],
                locale="id-ID",
            )
            page = context.pages[0]

            for i, (kode_kat, nama_kat) in enumerate(target):
                cek_kategori(page, kode_kat, nama_kat)
                if i < len(target) - 1:
                    jeda_acak(2.5, 5.5, alasan="rate limiting antar kategori")

            # Gunakan sesi browser yang sama untuk mengecek detail & kuota member
            while True:
                kode_cek = input(
                    "\nKetik kode EX... untuk cek detail & kuota member (atau Enter untuk selesai): "
                ).strip().upper()

                if not kode_cek:
                    break
                if not kode_cek.startswith("EX"):
                    print("Kode tidak valid (harus diawali EX).")
                    continue

                jeda_acak(1.5, 3.0, alasan="rate limiting detail")
                ambil_detail_produk(page, kode_cek)

        except Exception as e:
            logging.critical(f"Gagal menjalankan browser Playwright: {e}")
        finally:
            if context:
                context.close()


if __name__ == "__main__":
    jalankan()
