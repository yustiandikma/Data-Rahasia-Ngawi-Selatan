from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

url = "https://jkt48.com"
folder_profil = (
    "./profil_chrome"  # Folder lokal untuk menyimpan cookie & sesi browser
)

with sync_playwright() as p:
  # Membuka browser dengan profil yang tersimpan di folder lokal
  context = p.chromium.launch_persistent_context(
      user_data_dir=folder_profil,
      channel="chrome",  # Gunakan Google Chrome asli di komputer
      headless=False,
      args=["--disable-blink-features=AutomationControlled"],
      locale="id-ID",
  )

  # launch_persistent_context otomatis membuka 1 tab kosong, jadi kita pakai tab itu
  page = context.pages[0]

  print("Membuka halaman...")
  page.goto(url, wait_until="domcontentloaded", timeout=60000)

  # Di jalankan pertama kali, biarkan terbuka agar kamu bisa memastikan
  # sudah lolos Cloudflare / halaman 403 dan cookie tersimpan ke folder
  input(
      "\nPastikan halaman beranda JKT48 sudah terbuka penuh.\nTekan ENTER di"
      " terminal untuk menyimpan sesi dan menutup browser..."
  )

  print("Judul Halaman:", page.title())

  # Ambil HTML setelah halaman terbuka
  soup = BeautifulSoup(page.content(), "html.parser")
  berita_pertama = soup.find("a", href=lambda h: h and "/news/detail/" in h)

  if berita_pertama:
    print("\n=== STRUKTUR HTML 1 BLOK BERITA ===")
    print(berita_pertama.prettify())
  else:
    print("\nBelum menemukan link /news/detail/.")

  context.close()
