import gzip
import random
from datetime import datetime, timedelta

from faker import Faker
from faker.providers import person as _person_provider

OUTPUT_FILE = "alosaurus_full_500k.sql.gz"  # .gz untuk hasil upload lebih cepat
JUMLAH_BESAR = 500_000  # Untuk seller, bidder, dan transaksi_escrow
JUMLAH_ITEM = 50_000    # Untuk item, kurasi_lot, dan sesi_lelang
BATCH_SIZE = 5_000      # Jumlah baris per satu statement INSERT (500K+ jadi lebih efisien)

random.seed(42)
Faker.seed(42)
faker = Faker()

# Ekstensi provider person untuk nama Indonesia (faker 18+)
# Modul id tidak tersedia di faker >= 40; default provider sudah cukup
# (fallback otomatis jika provider tidak ada).
try:
    _person_provider.id.ID.install(faker)
except (AttributeError, Exception):
    pass  # fallback ke nama default tetap aman


def esc(val):
    """Escape nilai untuk format SQL literal."""
    if val is None:
        return "NULL"
    if isinstance(val, (int, float)):
        return str(val)
    teks = str(val).replace("'", "''")
    return f"'{teks}'"


def tulis_batch_insert(f, nama_tabel, kolom_list, rows_generator):
    kolom_str = ", ".join(kolom_list)
    batch = []
    total = 0

    for row in rows_generator:
        vals = ", ".join(esc(v) for v in row)
        batch.append(f"({vals})")
        total += 1

        if len(batch) >= BATCH_SIZE:
            f.write(f"INSERT INTO {nama_tabel} ({kolom_str}) VALUES\n")
            f.write(",\n".join(batch) + ";\n\n")
            batch.clear()

    if batch:
        f.write(f"INSERT INTO {nama_tabel} ({kolom_str}) VALUES\n")
        f.write(",\n".join(batch) + ";\n\n")

    print(f"[OK] {nama_tabel:<22} -> {total:,} baris ditambahkan")


# ==========================================
# DATA REFERENSI & VARIABEL GENERATOR
# ==========================================
metode_pembayaran_data = [
    (1, "Saldo Dompet ALOSAURUS", "Internal Wallet", 0, "Aktif"),
    (2, "QRIS Instant", "E-Wallet / QR", 1500, "Aktif"),
    (3, "BCA Virtual Account", "Transfer Bank", 4000, "Aktif"),
    (4, "Mandiri Virtual Account", "Transfer Bank", 4000, "Aktif"),
    (5, "GoPay / DANA", "E-Wallet", 2000, "Aktif"),
]

jenis_pajak_data = [
    (1, "PPN-JASA-11", "PPN Jasa Platform Digital (11%)", 11.00, "biaya_aplikasi", "Nonaktif"),
    (2, "PPN-JASA-12", "PPN Jasa Platform Digital (12%)", 12.00, "biaya_aplikasi", "Aktif"),
    (3, "PPN-PMSE-12", "PPN Perdagangan Melalui Sistem Elektronik (12%)", 12.00, "harga_terbentuk", "Aktif"),
    (4, "BEBAS-PAJAK", "Transaksi Bebas Pajak / Promo Subsidi", 0.00, "harga_terbentuk", "Aktif"),
]

nama_depan = [
    "Arka", "Raka", "Nanda", "Bima", "Dimas", "Salsa", "Reza", "Kevin",
    "Fajar", "Putri", "Bagas", "Tari", "Rizky", "Ayu", "Gilang", "Nadia",
    "Ilham", "Vina", "Galih", "Citra", "Farhan", "Dinda", "Bayu", "Tiara",
]
nama_belakang = [
    "Pratama", "Saputra", "Wijaya", "Mahendra", "Kusuma", "Hidayat", "Nugroho",
    "Ramadhan", "Permana", "Santoso", "Utami", "Lestari", "Setiawan", "Wibowo",
]
suffix_toko = ["Gaming Store", "Digital Vault", "Rare Items", "Pro Accounts", "Vault", "Market", "ID", "Hub"]
status_verif_seller = ["Terverifikasi", "Terverifikasi", "Terverifikasi", "Belum Verifikasi"]
status_akun_bidder = ["Aktif", "Aktif", "Aktif", "Aktif", "Terbatas"]

contoh_item = [
    (1, 5, "Akun MLBB Mythical Immortal Full Skin Collector", 2_500_000, 1),
    (2, 3, "Valorant Points 5350 VP Voucher", 520_000, 25),
    (3, 5, "AWP Dragon Lore Factory New", 18_500_000, 1),
    (1, 4, "Akun Genshin AR60 C6 Neuvillette + Furina", 3_200_000, 1),
    (2, 2, "Gift Card Robux 4500", 650_000, 15),
    (3, 4, "Karambit Doppler Phase 2", 9_400_000, 2),
    (2, 1, "Weekly Diamond Pass Bundle x5", 135_000, 50),
    (1, 4, "Akun Valorant Radiant Peak + Champions Bundle", 4_100_000, 1),
]

status_serah_terima_list = [
    "Selesai - Dana Cair ke Seller",
    "Selesai - Dana Cair ke Seller",
    "Selesai - Dana Cair ke Seller",
    "Menunggu Serah Terima Aset",
    "Dalam Verifikasi Kurator",
]
catatan_list = [
    "Pelunasan via Saldo Tertahan; aset digital telah dikonfirmasi buyer",
    "Pembayaran lunas via VA; seller sedang proses serah terima data akun",
    "Trade offer Steam dikonfirmasi; dana diteruskan ke seller",
    "Voucher digital terkirim otomatis ke email buyer",
]

biaya_metode_map = {row[0]: row[3] for row in metode_pembayaran_data}
pajak_map = {row[0]: (row[3] / 100.0, row[4]) for row in jenis_pajak_data}
base_time = datetime(2026, 1, 1, 8, 0, 0)


# ==========================================
# GENERATOR FUNCTIONS
# ==========================================
def gen_seller_rows():
    for i in range(1, JUMLAH_BESAR + 1):
        nama_seller = f"{faker.first_name()} {suffix_toko[random.randint(0, len(suffix_toko)-1)]} #{i}"
        email_seller = faker.email()  # realistische email
        yield (
            i,
            nama_seller,
            email_seller,
            random.choice(status_verif_seller),
            round(random.uniform(3.8, 5.0), 1),
        )


def gen_bidder_rows():
    for i in range(1, JUMLAH_BESAR + 1):
        nama_bidder = f"{faker.first_name()} {faker.last_name()}"
        email_bidder = faker.email()
        yield (
            i,
            nama_bidder,
            email_bidder,
            random.randrange(100_000, 30_000_000, 50_000),
            random.choice([0, 0, 0, 500_000, 1_500_000, 2_600_000]),
            random.choice(status_akun_bidder),
        )


def gen_item_rows():
    for i in range(1, JUMLAH_ITEM + 1):
        kat, rar, nama_itm, harga, stok = contoh_item[i % len(contoh_item)]
        yield (
            i, f"ALO-ITM-{i:06d}", random.randint(1, JUMLAH_BESAR),
            kat, random.randint(1, 5), rar, f"{nama_itm} #{i}",
            harga, stok, "Tersedia"
        )


def gen_kurasi_rows():
    for i in range(1, JUMLAH_ITEM + 1):
        kat = contoh_item[i % len(contoh_item)][0]
        jalur = 1 if kat in (1, 3) else 2
        yield (i, i, jalur, "Disetujui", "Siap Tayang", "Lolos verifikasi kurator")


def gen_sesi_rows():
    for i in range(1, JUMLAH_ITEM + 1):
        harga = contoh_item[i % len(contoh_item)][3]
        mulai = base_time + timedelta(minutes=i * 5)
        selesai = mulai + timedelta(minutes=30)
        kelipatan = 50_000 if harga < 5_000_000 else 250_000
        harga_akhir = harga + (kelipatan * random.randint(1, 10))
        yield (
            i, i,
            mulai.strftime("%Y-%m-%d %H:%M:%S"),
            selesai.strftime("%Y-%m-%d %H:%M:%S"),
            kelipatan, harga_akhir, random.randint(1, JUMLAH_BESAR), "Selesai"
        )


def gen_transaksi_rows():
    start_trx = datetime(2026, 1, 1, 9, 0, 0)
    catatan_transaksi_list = [
        faker.sentence(nb_words=8) for _ in range(10)
    ]
    for i in range(1, JUMLAH_BESAR + 1):
        id_sesi = (i % JUMLAH_ITEM) + 1
        id_bidder = random.randint(1, JUMLAH_BESAR)
        id_metode = random.randint(1, 5)
        id_pajak = random.choice([2, 2, 2, 3, 4])

        harga_terbentuk = random.randrange(150_000, 20_000_000, 50_000)
        biaya_aplikasi = int(harga_terbentuk * 0.05)

        tarif, dasar = pajak_map[id_pajak]
        objek_pajak = biaya_aplikasi if dasar == "biaya_aplikasi" else harga_terbentuk
        nominal_pajak = int(objek_pajak * tarif)

        biaya_layanan = biaya_metode_map[id_metode]
        total_bayar_bidder = harga_terbentuk + nominal_pajak + biaya_layanan
        dana_bersih_seller = harga_terbentuk - biaya_aplikasi

        waktu_trx = (start_trx + timedelta(seconds=i * 15)).strftime("%Y-%m-%d %H:%M:%S")

        yield (
            i,
            f"ALO-TRX-{i:06d}",
            id_sesi,
            id_bidder,
            id_metode,
            id_pajak,
            harga_terbentuk,
            biaya_aplikasi,
            nominal_pajak,
            total_bayar_bidder,
            dana_bersih_seller,
            waktu_trx,
            random.choice(status_serah_terima_list),
            random.choice(catatan_transaksi_list),
        )


# ==========================================
# PENULISAN KE 1 FILE SQL TUNGGAL
# ==========================================
schema_sql = """-- ============================================================================
-- FULL DATABASE DUMP: ALOSAURUS (500K Seller, 500K Bidder, 500K Transaksi)
-- Kompatibel dengan PostgreSQL & MariaDB
-- ============================================================================

BEGIN;

DROP TABLE IF EXISTS transaksi_escrow;
DROP TABLE IF EXISTS sesi_lelang;
DROP TABLE IF EXISTS kurasi_lot;
DROP TABLE IF EXISTS item;
DROP TABLE IF EXISTS bidder;
DROP TABLE IF EXISTS seller;
DROP TABLE IF EXISTS jenis_pajak;
DROP TABLE IF EXISTS metode_pembayaran;
DROP TABLE IF EXISTS jalur_penjualan;
DROP TABLE IF EXISTS platform;
DROP TABLE IF EXISTS rarity;
DROP TABLE IF EXISTS kategori;

CREATE TABLE kategori (
    id INT PRIMARY KEY,
    nama_kategori VARCHAR(50) NOT NULL
);

CREATE TABLE rarity (
    id INT PRIMARY KEY,
    nama_rarity VARCHAR(30) NOT NULL
);

CREATE TABLE platform (
    id INT PRIMARY KEY,
    nama_platform VARCHAR(50) NOT NULL
);

CREATE TABLE jalur_penjualan (
    id INT PRIMARY KEY,
    nama_jalur VARCHAR(50) NOT NULL
);

CREATE TABLE metode_pembayaran (
    id INT PRIMARY KEY,
    nama_metode VARCHAR(60) NOT NULL,
    kategori_metode VARCHAR(40) NOT NULL,
    biaya_layanan_tetap BIGINT NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE jenis_pajak (
    id INT PRIMARY KEY,
    kode_pajak VARCHAR(30) NOT NULL UNIQUE,
    nama_pajak VARCHAR(100) NOT NULL,
    persentase_tarif DECIMAL(5,2) NOT NULL,
    dasar_pengenaan VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE seller (
    id INT PRIMARY KEY,
    nama_seller VARCHAR(100) NOT NULL,
    kontak VARCHAR(100) NOT NULL,
    status_verifikasi VARCHAR(30) NOT NULL,
    rating DECIMAL(3,1) NOT NULL
);

CREATE TABLE bidder (
    id INT PRIMARY KEY,
    nama_bidder VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    saldo_tersedia BIGINT NOT NULL DEFAULT 0,
    saldo_tertahan BIGINT NOT NULL DEFAULT 0,
    status_akun VARCHAR(20) NOT NULL
);

CREATE TABLE item (
    id INT PRIMARY KEY,
    kode_item VARCHAR(30) NOT NULL UNIQUE,
    id_seller INT NOT NULL REFERENCES seller(id),
    id_kategori INT NOT NULL REFERENCES kategori(id),
    id_platform INT NOT NULL REFERENCES platform(id),
    id_rarity INT NOT NULL REFERENCES rarity(id),
    nama_item VARCHAR(150) NOT NULL,
    harga_dasar BIGINT NOT NULL,
    stok INT NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE kurasi_lot (
    id INT PRIMARY KEY,
    id_item INT NOT NULL REFERENCES item(id),
    id_jalur_penjualan INT NOT NULL REFERENCES jalur_penjualan(id),
    status_kurasi VARCHAR(30) NOT NULL,
    status_lot VARCHAR(30) NOT NULL,
    catatan_kurator TEXT
);

CREATE TABLE sesi_lelang (
    id INT PRIMARY KEY,
    id_kurasi_lot INT NOT NULL REFERENCES kurasi_lot(id),
    waktu_mulai TIMESTAMP NOT NULL,
    waktu_selesai TIMESTAMP NOT NULL,
    kelipatan_bid BIGINT NOT NULL,
    harga_saat_ini BIGINT NOT NULL,
    id_pemenang_sementara INT REFERENCES bidder(id),
    status_sesi VARCHAR(30) NOT NULL
);

CREATE TABLE transaksi_escrow (
    id INT PRIMARY KEY,
    kode_transaksi VARCHAR(30) NOT NULL UNIQUE,
    id_sesi_lelang INT NOT NULL REFERENCES sesi_lelang(id),
    id_bidder INT NOT NULL REFERENCES bidder(id),
    id_metode_pembayaran INT NOT NULL REFERENCES metode_pembayaran(id),
    id_jenis_pajak INT NOT NULL REFERENCES jenis_pajak(id),
    harga_terbentuk BIGINT NOT NULL,
    biaya_aplikasi BIGINT NOT NULL,
    nominal_pajak BIGINT NOT NULL,
    total_bayar_bidder BIGINT NOT NULL,
    dana_bersih_seller BIGINT NOT NULL,
    waktu_transaksi TIMESTAMP NOT NULL,
    status_serah_terima VARCHAR(50) NOT NULL,
    catatan_transaksi TEXT
);

"""

print(f"Memulai pembuatan {OUTPUT_FILE} ...")
with gzip.open(OUTPUT_FILE, "wt", encoding="utf-8", compresslevel=6) as f:
    # 1. DDL
    f.write(schema_sql)
    print("[OK] DDL Schema             -> Ditulis")

    # 2. Master Data
    tulis_batch_insert(f, "kategori", ["id", "nama_kategori"], [
        (1, "Akun Game"), (2, "Utilitas"), (3, "Item Langka")
    ])
    tulis_batch_insert(f, "rarity", ["id", "nama_rarity"], [
        (1, "Common"), (2, "Rare"), (3, "Epic"), (4, "Legendary"), (5, "Mythic")
    ])
    tulis_batch_insert(f, "platform", ["id", "nama_platform"], [
        (1, "Mobile Legends"), (2, "Valorant"), (3, "Genshin Impact"),
        (4, "Steam (CS2 / Dota 2)"), (5, "Roblox")
    ])
    tulis_batch_insert(f, "jalur_penjualan", ["id", "nama_jalur"], [
        (1, "Live Auction"), (2, "Direct Flash Sale")
    ])
    tulis_batch_insert(
        f, "metode_pembayaran",
        ["id", "nama_metode", "kategori_metode", "biaya_layanan_tetap", "status"],
        metode_pembayaran_data
    )
    tulis_batch_insert(
        f, "jenis_pajak",
        ["id", "kode_pajak", "nama_pajak", "persentase_tarif", "dasar_pengenaan", "status"],
        jenis_pajak_data
    )

    # 3. 500K Seller & 500K Bidder
    tulis_batch_insert(
        f, "seller",
        ["id", "nama_seller", "kontak", "status_verifikasi", "rating"],
        gen_seller_rows()
    )
    tulis_batch_insert(
        f, "bidder",
        ["id", "nama_bidder", "email", "saldo_tersedia", "saldo_tertahan", "status_akun"],
        gen_bidder_rows()
    )

    # 4. 50K Item, Kurasi, Sesi Lelang
    tulis_batch_insert(
        f, "item",
        ["id", "kode_item", "id_seller", "id_kategori", "id_platform", "id_rarity", "nama_item", "harga_dasar", "stok", "status"],
        gen_item_rows()
    )
    tulis_batch_insert(
        f, "kurasi_lot",
        ["id", "id_item", "id_jalur_penjualan", "status_kurasi", "status_lot", "catatan_kurator"],
        gen_kurasi_rows()
    )
    tulis_batch_insert(
        f, "sesi_lelang",
        ["id", "id_kurasi_lot", "waktu_mulai", "waktu_selesai", "kelipatan_bid", "harga_saat_ini", "id_pemenang_sementara", "status_sesi"],
        gen_sesi_rows()
    )

    # 5. 500K Transaksi Escrow
    tulis_batch_insert(
        f, "transaksi_escrow",
        [
            "id", "kode_transaksi", "id_sesi_lelang", "id_bidder",
            "id_metode_pembayaran", "id_jenis_pajak", "harga_terbentuk",
            "biaya_aplikasi", "nominal_pajak", "total_bayar_bidder",
            "dana_bersih_seller", "waktu_transaksi", "status_serah_terima",
            "catatan_transaksi"
        ],
        gen_transaksi_rows()
    )

    f.write("COMMIT;\n")

print(f"\nSelesai! File tunggal berhasil dibuat: {OUTPUT_FILE}")
