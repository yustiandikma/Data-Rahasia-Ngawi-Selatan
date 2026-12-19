import json
import os
import random
import time
from urllib.parse import parse_qs, urlparse
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# Daftar kategori yang ingin dipantau
KATEGORI_LIST = {
    "DIGITAL_PHOTOBOOK": (
        "https://jkt48.com/what-are-exclusive/all?category=DIGITAL_PHOTOBOOK"
    ),
    "PHOTOCARD": "https://jkt48.com/what-are-exclusive/all?category=PHOTOCARD",
    "TWO_SHOT": "https://jkt48.com/what-are-exclusive/all?category=TWO_SHOT",
}

FILE_RIWAYAT = "riwayat_exclusive.json"

# 1. Baca riwayat kode yang sudah pernah tercatat
if os.path.exists(FILE_RIWAYAT):
  with open(FILE_RIWAYAT, "r", encoding="utf-8") as f:
    riwayat = json.load(f)
else:
  riwayat = {}

produk_baru = []

# 2. Jalankan Playwright Persistent Context untuk mengecek semua kategori
with sync_playwright() as p:
  context = p.chromium.launch_persistent_context(
      user_data_dir="./profil_chrome",
      channel="chrome",
      headless=False,
      args=["--disable-blink-features=AutomationControlled"],
      locale="id-ID",
  )
  page = context.pages[0]

  for nama_kategori, url_katalog in KATEGORI_LIST.items():
    print(f"Mengecek kategori: {nama_kategori}...")
    page.goto(url_katalog, wait_until="domcontentloaded", timeout=60000)

    # Jeda acak agar aman dari rate limit
    page.wait_for_timeout(random.randint(4000, 6000))

    soup = BeautifulSoup(page.content(), "html.parser")
    semua_link = soup.find_all(
        "a", href=lambda h: h and "/purchase/exclusive?code=" in h
    )

    for a in semua_link:
      href = a["href"]
      if href.startswith("/"):
        href = "https://jkt48.com" + href

      kode = parse_qs(urlparse(href).query).get("code", [None])[0]
      if not kode:
        continue

      judul = a.get_text(separator=" ", strip=True)

      # Cek apakah kode belum ada di riwayat
      if kode not in riwayat:
        item = {
            "kode": kode,
            "kategori": nama_kategori,
            "judul": judul,
            "url": href,
        }
        produk_baru.append(item)
        riwayat[kode] = item

    # Jeda sebelum pindah ke kategori berikutnya
    time.sleep(random.uniform(2, 4))

  context.close()

# 3. Simpan riwayat terbaru
with open(FILE_RIWAYAT, "w", encoding="utf-8") as f:
  json.dump(riwayat, f, indent=2, ensure_ascii=False)

# 4. Tampilkan hanya item yang baru ditemukan
print("\n=== HASIL PENGECEKAN ===")
if produk_baru:
  print(f"Ditemukan {len(produk_baru)} halaman baru!")
  for item in produk_baru:
    print(
        f"- [{item['kategori']}] {item['kode']} | {item['judul']} ->"
        f" {item['url']}"
    )
else:
  print("Belum ada halaman eksklusif baru di ketiga kategori.")
