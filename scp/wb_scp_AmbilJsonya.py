import csv
from playwright.sync_api import sync_playwright

KODE = "EX6FB0"
URL_HALAMAN = f"https://jkt48.com/purchase/exclusive?code={KODE}"
URL_API_TARGET = f"/api/v1/exclusives/{KODE}?lang=id"

data_json = None


def tangkap_json(response):
  global data_json
  # Tangkap hanya endpoint detail utama (bukan /bonus atau /pricing)
  if URL_API_TARGET in response.url and response.status == 200:
    try:
      payload = response.json()
      # Pastikan 'data' berbentuk dict (object), bukan list
      if isinstance(payload.get("data"), dict):
        data_json = payload
    except Exception as e:
      print("Gagal membaca JSON:", e)


with sync_playwright() as p:
  context = p.chromium.launch_persistent_context(
      user_data_dir="./profil_chrome",
      channel="chrome",
      headless=False,
      args=["--disable-blink-features=AutomationControlled"],
      locale="id-ID",
  )
  page = context.pages[0]
  page.on("response", tangkap_json)

  print(f"Membuka {URL_HALAMAN} dan menunggu API JSON...")
  page.goto(URL_HALAMAN, wait_until="domcontentloaded", timeout=60000)

  for _ in range(15):
    if data_json:
      break
    page.wait_for_timeout(1000)

  context.close()

if data_json and isinstance(data_json.get("data"), dict):
  data = data_json["data"]
  print(f"\nBerhasil menangkap API!")
  print(f"Judul    : {data['title']} ({data['code']})")
  print(f"Kategori : {data['category']}")
  print(f"Harga    : Rp{data['default_price']:,}")
  print(f"Cover    : {data['thumbnail_image']}")

  nama_file = f"jadwal_{KODE}.csv"
  with open(nama_file, mode="w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow(
        ["Tanggal", "Sesi", "Jam", "Jalur", "Member", "Kuota Tersedia"]
    )

    for sesi in data.get("session", []):
      tanggal = sesi["date"]
      label_sesi = sesi["label"]
      jam = f"{sesi['start_time']} - {sesi['end_time']}"

      for detail in sesi.get("session_detail", []):
        status_kuota = (
            "Tersedia" if detail["quota_available"] else "Habis / Sold Out"
        )
        writer.writerow([
            tanggal,
            label_sesi,
            jam,
            detail["label"],
            detail["jkt48_member_name"],
            status_kuota,
        ])

  print(f"Selesai! Jadwal & status kuota disimpan ke {nama_file}")
else:
  print("\nAPI JSON detail utama belum tertangkap.")
