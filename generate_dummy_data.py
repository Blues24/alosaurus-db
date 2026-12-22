import gzip
import json
import random
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

import bcrypt
from faker import Faker
from faker.providers import person as _person_provider

OUTPUT_FILE = "alosaurus_full_500k.sql.gz"  # .gz untuk hasil upload lebih cepat
JUMLAH_BESAR = 500_000      # Untuk seller dan bidder
JUMLAH_ITEM = 50_000        # Untuk item, kurasi_lot, dan sesi_lelang
JUMLAH_SESI_AKTIF = 10      # Sesi live agar bidding, anti-snipe & settlement ticker langsung jalan
JUMLAH_SESI_MENUNGGU = 5    # Sesi terjadwal yang belum dimulai
JUMLAH_SESI_SELESAI = JUMLAH_ITEM - JUMLAH_SESI_AKTIF - JUMLAH_SESI_MENUNGGU
BATCH_SIZE = 5_000          # Jumlah baris per satu statement INSERT

PLATFORM_FEE_PCT = Decimal("0.05")

# Kredensial akun dev/demo (di-hash sekali per role menggunakan bcrypt $2a$ cost 10
# agar kompatibel dengan Go/Java dan pembuatan 500K baris tetap cepat):
#   id=1  admin@alosaurus.local       / admin123     (role='admin')
#   id=2  operator@alosaurus.local    / operator123  (role='operator')
#   id=3  bidder.demo@alosaurus.local / bidder123    (role='bidder')
#   id=4+ <nama>.<belakang><id>@mail.com / bidder123 (role='bidder')
DEMO_PASSWORDS = {
    "admin": "admin123",
    "operator": "operator123",
    "bidder": "bidder123",
}
BCRYPT_ROUNDS = 10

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
    """Escape nilai untuk format SQL literal (MySQL/MariaDB)."""
    if val is None:
        return "NULL"
    if isinstance(val, (int, float, Decimal)):
        return str(val)
    teks = str(val).replace("\\", "\\\\").replace("'", "''")
    return f"'{teks}'"


def slug_email_part(text):
    """Normalisasi teks menjadi karakter ASCII alfanumerik huruf kecil untuk email."""
    cleaned = re.sub(r"[^a-z0-9]", "", text.lower())
    return cleaned or "user"


def round_half_up(value):
    """Pembulatan half-away-from-zero agar identik dengan math.Round di Go untuk nilai >= 0."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def hash_password_once(plaintext):
    """Hash password plaintext dengan bcrypt $2a$ (kompatibel lintas bahasa)."""
    return bcrypt.hashpw(
        plaintext.encode("utf-8"),
        bcrypt.gensalt(rounds=BCRYPT_ROUNDS, prefix=b"2a"),
    ).decode("ascii")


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

rarity_data = [
    (1, "Common"), (2, "Rare"), (3, "Epic"), (4, "Legendary"), (5, "Mythic")
]
rarity_map = {row[0]: row[1] for row in rarity_data}

system_config_data = [
    ("auction_duration_sec", "30", "Default durasi sesi lelang dalam detik"),
    ("anti_snipe_window_sec", "30", "Jendela anti-snipe sebelum waktu selesai (detik)"),
    ("settlement_grace_sec", "10", "Grace period sebelum settlement ticker memproses sesi (detik)"),
    ("heartbeat_interval_sec", "15", "Interval heartbeat WebSocket (detik)"),
    ("max_bid_per_user", "100", "Batas maksimum bid per user per sesi"),
    ("min_bid_increments", "50000", "Kelipatan kenaikan bid minimum default (IDR)"),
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
pajak_map = {row[0]: (Decimal(str(row[3])) / Decimal("100"), row[4]) for row in jenis_pajak_data}
base_time = datetime(2026, 1, 1, 8, 0, 0)
now_time = datetime.now().replace(microsecond=0)


def compute_fees(harga_terbentuk, id_pajak, id_metode):
    """Hitung biaya aplikasi, pajak, total bayar, dan dana bersih seller.
    Identik dengan internal/service/fees.go (math.Round pada nilai >= 0).
    """
    harga_dec = Decimal(harga_terbentuk)
    biaya_aplikasi = round_half_up(harga_dec * PLATFORM_FEE_PCT)

    tarif, dasar = pajak_map[id_pajak]
    objek_pajak = biaya_aplikasi if dasar == "biaya_aplikasi" else harga_terbentuk
    nominal_pajak = round_half_up(Decimal(objek_pajak) * tarif)

    biaya_layanan = biaya_metode_map[id_metode]
    total_bayar_bidder = harga_terbentuk + nominal_pajak + biaya_layanan
    dana_bersih_seller = harga_terbentuk - biaya_aplikasi
    return biaya_aplikasi, nominal_pajak, total_bayar_bidder, dana_bersih_seller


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


def gen_bidder_rows(password_hashes, active_holds):
    # Akun seed eksplisit untuk testing role/auth (saldo_tertahan=0)
    seeded_accounts = [
        (1, "Admin ALOSAURUS", "admin@alosaurus.local", password_hashes["admin"], "admin", 50_000_000, 0, "Aktif"),
        (2, "Operator ALOSAURUS", "operator@alosaurus.local", password_hashes["operator"], "operator", 50_000_000, 0, "Aktif"),
        (3, "Demo Bidder", "bidder.demo@alosaurus.local", password_hashes["bidder"], "bidder", 50_000_000, 0, "Aktif"),
    ]
    for row in seeded_accounts:
        yield row

    bidder_hash = password_hashes["bidder"]
    for i in range(len(seeded_accounts) + 1, JUMLAH_BESAR + 1):
        first = faker.first_name()
        last = faker.last_name()
        nama_bidder = f"{first} {last}"
        email_bidder = f"{slug_email_part(first)}.{slug_email_part(last)}{i}@mail.com"

        if i in active_holds:
            # Incumbent winner sesi 'Aktif': saldo_tertahan == harga_saat_ini,
            # akun wajib 'Aktif', dan saldo_tersedia cukup untuk pajak/layanan saat settle.
            saldo_tertahan = active_holds[i]
            saldo_tersedia = random.randrange(5_000_000, 30_000_000, 50_000)
            status_akun = "Aktif"
        else:
            saldo_tertahan = 0
            saldo_tersedia = random.randrange(100_000, 30_000_000, 50_000)
            status_akun = random.choice(status_akun_bidder)

        yield (
            i,
            nama_bidder,
            email_bidder,
            bidder_hash,
            "bidder",
            saldo_tersedia,
            saldo_tertahan,
            status_akun,
        )


def build_item_rows():
    """Buat seluruh baris item sekaligus map id_item -> id_seller untuk menjaga invarian."""
    item_rows = []
    item_seller = {}
    for i in range(1, JUMLAH_ITEM + 1):
        kat, rar, nama_itm, harga, stok = contoh_item[i % len(contoh_item)]
        id_seller = random.randint(1, JUMLAH_BESAR)
        # Hindari seller id bentrok dengan akun seed/incumbent id 1..30 agar demo bidding aman
        if i > JUMLAH_SESI_SELESAI and id_seller <= 30:
            id_seller += 100
        item_seller[i] = id_seller
        item_rows.append((
            i, f"ALO-ITM-{i:06d}", id_seller,
            kat, random.randint(1, 5), rar, f"{nama_itm} #{i}",
            harga, stok, "Tersedia"
        ))
    return item_rows, item_seller


def gen_kurasi_rows():
    for i in range(1, JUMLAH_ITEM + 1):
        kat = contoh_item[i % len(contoh_item)][0]
        jalur = 1 if kat in (1, 3) else 2
        yield (i, i, jalur, "Disetujui", "Siap Tayang", "Lolos verifikasi kurator")


def gen_item_variant_rows():
    """Seed minimal item_variants: item 2 (selaras fixture WSS) dan item pada sesi 'Aktif'."""
    target_item_ids = [2] + list(range(JUMLAH_SESI_SELESAI + 1, JUMLAH_SESI_SELESAI + JUMLAH_SESI_AKTIF + 1))
    rows = []
    variant_id = 1
    for item_id in target_item_ids:
        rar_id = contoh_item[item_id % len(contoh_item)][1]
        rows.append((variant_id, item_id, "serial", f"ALO-SN-{item_id:06d}"))
        variant_id += 1
        rows.append((variant_id, item_id, "level", rarity_map[rar_id]))
        variant_id += 1
    return rows


def build_sesi_data(item_seller):
    """Bangun sesi_lelang, riwayat_bid (sesi 'Aktif'), active_holds, settled_sessions,
    serta seed minimal settlement_ledger, auction_watchers, notifications, dan auction_events.
    """
    sesi_rows = []
    riwayat_bid_rows = []
    settled_sessions = []
    settlement_ledger_rows = []
    watcher_rows = []
    notification_rows = []
    auction_event_rows = []
    active_holds = {}

    # Offset waktu selesai sesi 'Aktif' (beberapa mendekati expiry untuk demo anti-snipe & ticker)
    active_end_offsets = [
        timedelta(minutes=2),
        timedelta(minutes=5),
        timedelta(minutes=10),
        timedelta(minutes=30),
        timedelta(hours=1),
        timedelta(hours=2),
        timedelta(hours=4),
        timedelta(hours=6),
        timedelta(hours=12),
        timedelta(hours=24),
    ]

    riwayat_id = 1
    ledger_id = 1
    notif_id = 1
    event_id = 1
    next_incumbent_id = 4  # id 1=admin, 2=operator, 3=demo bidder (bersih tanpa hold)

    for i in range(1, JUMLAH_ITEM + 1):
        harga_dasar = contoh_item[i % len(contoh_item)][3]
        kelipatan = 50_000 if harga_dasar < 5_000_000 else 250_000

        if i <= JUMLAH_SESI_SELESAI:
            mulai = base_time + timedelta(minutes=i * 5)
            selesai = mulai + timedelta(minutes=30)
            harga_akhir = harga_dasar + (kelipatan * random.randint(1, 10))
            id_pemenang = random.randint(4, JUMLAH_BESAR)
            status_sesi = "Selesai"
            sesi_rows.append((
                i, i,
                mulai.strftime("%Y-%m-%d %H:%M:%S"),
                selesai.strftime("%Y-%m-%d %H:%M:%S"),
                kelipatan, harga_akhir, id_pemenang, status_sesi,
            ))
            settled_sessions.append((i, id_pemenang, harga_akhir, selesai))

        elif i <= JUMLAH_SESI_SELESAI + JUMLAH_SESI_AKTIF:
            idx = i - JUMLAH_SESI_SELESAI - 1
            offset_selesai = active_end_offsets[idx % len(active_end_offsets)]
            mulai = now_time - timedelta(minutes=30)
            selesai = now_time + offset_selesai
            mulai_str = mulai.strftime("%Y-%m-%d %H:%M:%S")

            # Pilih incumbent unik agar 1 bidder memegang tepat 1 sesi aktif
            incumbent_id = next_incumbent_id
            while incumbent_id == item_seller[i]:
                incumbent_id += 1
            next_incumbent_id = incumbent_id + 1

            bid_steps = 3
            harga_saat_ini = harga_dasar + kelipatan * bid_steps
            active_holds[incumbent_id] = harga_saat_ini

            sesi_rows.append((
                i, i,
                mulai_str,
                selesai.strftime("%Y-%m-%d %H:%M:%S"),
                kelipatan, harga_saat_ini, incumbent_id, "Aktif",
            ))

            # Event sesi dimulai
            auction_event_rows.append((
                event_id, i, "started", None, "Menunggu", "Aktif",
                json.dumps({"start_price": harga_dasar}),
                f"{mulai_str}.000",
            ))
            event_id += 1

            # Seed riwayat_bid audit log (berakhir pada incumbent_id & harga_saat_ini)
            # serta settlement_ledger (ter-rekonsiliasi dengan saldo_tertahan),
            # notifications (bid_outbid), auction_events (bid), dan auction_watchers.
            prev_bidder_a = 100 + idx * 2
            prev_bidder_b = 101 + idx * 2
            bid_sequence = [
                (prev_bidder_a, harga_dasar + kelipatan, mulai + timedelta(minutes=5)),
                (prev_bidder_b, harga_dasar + kelipatan * 2, mulai + timedelta(minutes=12)),
                (incumbent_id, harga_saat_ini, mulai + timedelta(minutes=20)),
            ]

            prev_winner = None
            prev_amount = 0
            for b_id, nominal, waktu in bid_sequence:
                waktu_str = waktu.strftime("%Y-%m-%d %H:%M:%S")
                riwayat_bid_rows.append((riwayat_id, i, b_id, nominal, waktu_str))
                auction_event_rows.append((
                    event_id, i, "bid", b_id, "Aktif", "Aktif",
                    json.dumps({"bid_id": riwayat_id, "amount": nominal}),
                    f"{waktu_str}.000",
                ))
                event_id += 1

                if prev_winner is not None:
                    # Release hold bidder sebelumnya (type=2, delta=+prev_amount)
                    settlement_ledger_rows.append((
                        ledger_id, None, i, prev_winner, prev_amount, 2,
                        f"outbid-release-sesi-{i}-bid-{riwayat_id}", waktu_str,
                    ))
                    ledger_id += 1
                    notification_rows.append((
                        notif_id, prev_winner, i, "bid_outbid",
                        json.dumps({"auction_id": i, "new_amount": nominal, "your_amount": prev_amount}),
                        0, waktu_str,
                    ))
                    notif_id += 1

                # Hold saldo bidder baru (type=0, delta=-nominal)
                settlement_ledger_rows.append((
                    ledger_id, None, i, b_id, -nominal, 0,
                    f"bid-hold-sesi-{i}-bid-{riwayat_id}", waktu_str,
                ))
                ledger_id += 1

                prev_winner = b_id
                prev_amount = nominal
                riwayat_id += 1

            # Demo bidder (id=3) memantau 3 sesi aktif pertama; bidder terdahulu memantau sesinya
            if idx < 3:
                watcher_rows.append((3, i, mulai_str))
            watcher_rows.append((prev_bidder_a, i, (mulai + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")))
            watcher_rows.append((prev_bidder_b, i, (mulai + timedelta(minutes=12)).strftime("%Y-%m-%d %H:%M:%S")))

        else:
            idx = i - JUMLAH_SESI_SELESAI - JUMLAH_SESI_AKTIF
            mulai = now_time + timedelta(hours=idx)
            selesai = mulai + timedelta(hours=1)
            sesi_rows.append((
                i, i,
                mulai.strftime("%Y-%m-%d %H:%M:%S"),
                selesai.strftime("%Y-%m-%d %H:%M:%S"),
                kelipatan, harga_dasar, None, "Menunggu",
            ))

    return (
        sesi_rows,
        active_holds,
        riwayat_bid_rows,
        settled_sessions,
        settlement_ledger_rows,
        watcher_rows,
        notification_rows,
        auction_event_rows,
    )


def gen_transaksi_rows(settled_sessions):
    catatan_transaksi_list = [
        faker.sentence(nb_words=8) for _ in range(10)
    ]
    for trx_id, (id_sesi, id_bidder, harga_terbentuk, waktu_selesai) in enumerate(settled_sessions, start=1):
        id_metode = random.randint(1, 5)
        id_pajak = random.choice([2, 2, 2, 3, 4])

        biaya_aplikasi, nominal_pajak, total_bayar_bidder, dana_bersih_seller = compute_fees(
            harga_terbentuk, id_pajak, id_metode
        )
        waktu_trx = (waktu_selesai + timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")

        yield (
            trx_id,
            f"ALO-TRX-{trx_id:06d}",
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
-- FULL DATABASE DUMP: ALOSAURUS (500K Seller, 500K Bidder, 50K Sesi, 1:1 Escrow)
-- Target: MySQL / MariaDB (InnoDB)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS alosaurus_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
USE alosaurus_db;

DROP TABLE IF EXISTS settlement_ledger;
DROP TABLE IF EXISTS auction_events;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS auction_watchers;
DROP TABLE IF EXISTS bid_history_archive;
DROP TABLE IF EXISTS item_variants;
DROP TABLE IF EXISTS system_config;
DROP TABLE IF EXISTS transaksi_escrow;
DROP TABLE IF EXISTS riwayat_bid;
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
) ENGINE=InnoDB;

CREATE TABLE rarity (
    id INT PRIMARY KEY,
    nama_rarity VARCHAR(30) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE platform (
    id INT PRIMARY KEY,
    nama_platform VARCHAR(50) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE jalur_penjualan (
    id INT PRIMARY KEY,
    nama_jalur VARCHAR(50) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE metode_pembayaran (
    id INT PRIMARY KEY,
    nama_metode VARCHAR(60) NOT NULL,
    kategori_metode VARCHAR(40) NOT NULL,
    biaya_layanan_tetap BIGINT NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE jenis_pajak (
    id INT PRIMARY KEY,
    kode_pajak VARCHAR(30) NOT NULL UNIQUE,
    nama_pajak VARCHAR(100) NOT NULL,
    persentase_tarif DECIMAL(5,2) NOT NULL,
    dasar_pengenaan VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE seller (
    id INT PRIMARY KEY,
    nama_seller VARCHAR(100) NOT NULL,
    kontak VARCHAR(100) NOT NULL,
    status_verifikasi VARCHAR(30) NOT NULL,
    rating DECIMAL(3,1) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE bidder (
    id INT PRIMARY KEY,
    nama_bidder VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('bidder', 'operator', 'admin') NOT NULL DEFAULT 'bidder',
    saldo_tersedia BIGINT NOT NULL DEFAULT 0,
    saldo_tertahan BIGINT NOT NULL DEFAULT 0,
    status_akun VARCHAR(20) NOT NULL,
    UNIQUE KEY uq_bidder_email (email)
) ENGINE=InnoDB;

CREATE TABLE item (
    id INT PRIMARY KEY,
    kode_item VARCHAR(30) NOT NULL UNIQUE,
    id_seller INT NOT NULL,
    id_kategori INT NOT NULL,
    id_platform INT NOT NULL,
    id_rarity INT NOT NULL,
    nama_item VARCHAR(150) NOT NULL,
    harga_dasar BIGINT NOT NULL,
    stok INT NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_item_seller FOREIGN KEY (id_seller) REFERENCES seller(id),
    CONSTRAINT fk_item_kategori FOREIGN KEY (id_kategori) REFERENCES kategori(id),
    CONSTRAINT fk_item_platform FOREIGN KEY (id_platform) REFERENCES platform(id),
    CONSTRAINT fk_item_rarity FOREIGN KEY (id_rarity) REFERENCES rarity(id)
) ENGINE=InnoDB;

CREATE TABLE kurasi_lot (
    id INT PRIMARY KEY,
    id_item INT NOT NULL,
    id_jalur_penjualan INT NOT NULL,
    status_kurasi VARCHAR(30) NOT NULL,
    status_lot VARCHAR(30) NOT NULL,
    catatan_kurator TEXT,
    CONSTRAINT fk_kurasi_item FOREIGN KEY (id_item) REFERENCES item(id),
    CONSTRAINT fk_kurasi_jalur FOREIGN KEY (id_jalur_penjualan) REFERENCES jalur_penjualan(id)
) ENGINE=InnoDB;

CREATE TABLE sesi_lelang (
    id INT PRIMARY KEY,
    id_kurasi_lot INT NOT NULL,
    waktu_mulai TIMESTAMP NOT NULL,
    waktu_selesai TIMESTAMP NOT NULL,
    kelipatan_bid BIGINT NOT NULL,
    harga_saat_ini BIGINT NOT NULL,
    id_pemenang_sementara INT NULL,
    status_sesi VARCHAR(30) NOT NULL,
    CONSTRAINT fk_sesi_kurasi FOREIGN KEY (id_kurasi_lot) REFERENCES kurasi_lot(id),
    CONSTRAINT fk_sesi_pemenang FOREIGN KEY (id_pemenang_sementara) REFERENCES bidder(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS riwayat_bid (
    id INT AUTO_INCREMENT PRIMARY KEY,
    id_sesi_lelang INT NOT NULL,
    id_bidder INT NOT NULL,
    nominal_bid BIGINT NOT NULL,
    waktu_bid TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sesi (id_sesi_lelang),
    INDEX idx_bidder (id_bidder),
    CONSTRAINT fk_riwayat_bid_sesi FOREIGN KEY (id_sesi_lelang) REFERENCES sesi_lelang(id),
    CONSTRAINT fk_riwayat_bid_bidder FOREIGN KEY (id_bidder) REFERENCES bidder(id)
) ENGINE=InnoDB;

CREATE TABLE transaksi_escrow (
    id INT AUTO_INCREMENT PRIMARY KEY,
    kode_transaksi VARCHAR(50) NOT NULL UNIQUE,
    id_sesi_lelang INT NOT NULL,
    id_bidder INT NOT NULL,
    id_metode_pembayaran INT NOT NULL,
    id_jenis_pajak INT NOT NULL,
    harga_terbentuk BIGINT NOT NULL,
    biaya_aplikasi BIGINT NOT NULL,
    nominal_pajak BIGINT NOT NULL,
    total_bayar_bidder BIGINT NOT NULL,
    dana_bersih_seller BIGINT NOT NULL,
    waktu_transaksi TIMESTAMP NOT NULL,
    status_serah_terima ENUM(
        'Selesai - Dana Cair ke Seller',
        'Menunggu Serah Terima Aset',
        'Dalam Verifikasi Kurator'
    ) NOT NULL,
    catatan_transaksi TEXT,
    UNIQUE KEY uq_escrow_sesi (id_sesi_lelang),
    CONSTRAINT fk_escrow_sesi FOREIGN KEY (id_sesi_lelang) REFERENCES sesi_lelang(id),
    CONSTRAINT fk_escrow_bidder FOREIGN KEY (id_bidder) REFERENCES bidder(id),
    CONSTRAINT fk_escrow_metode FOREIGN KEY (id_metode_pembayaran) REFERENCES metode_pembayaran(id),
    CONSTRAINT fk_escrow_pajak FOREIGN KEY (id_jenis_pajak) REFERENCES jenis_pajak(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS settlement_ledger (
    id            INT            NOT NULL AUTO_INCREMENT,
    escrow_id     INT            NULL,
    auction_id    INT            NOT NULL,
    user_id       INT            NOT NULL,
    delta         BIGINT         NOT NULL,   -- signed: -amount on hold/settle, +amount on release
    type          TINYINT        NOT NULL,   -- 0=hold 1=settle 2=release/refund
    ref           VARCHAR(64)    NULL,
    created_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_ledger_escrow (escrow_id),
    KEY idx_ledger_user (user_id),
    CONSTRAINT fk_ledger_escrow  FOREIGN KEY (escrow_id)  REFERENCES transaksi_escrow (id),
    CONSTRAINT fk_ledger_user    FOREIGN KEY (user_id)    REFERENCES bidder (id),
    CONSTRAINT fk_ledger_auction FOREIGN KEY (auction_id) REFERENCES sesi_lelang (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS item_variants (
    id            INT            NOT NULL AUTO_INCREMENT,
    item_id       INT            NOT NULL,
    variant_key   VARCHAR(64)    NOT NULL,
    variant_value VARCHAR(255)   NULL,
    created_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_item_variant (item_id, variant_key),
    CONSTRAINT fk_variant_item FOREIGN KEY (item_id) REFERENCES item (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS auction_watchers (
    user_id       INT            NOT NULL,
    auction_id    INT            NOT NULL,
    created_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, auction_id),
    KEY idx_auction (auction_id),
    CONSTRAINT fk_watch_user    FOREIGN KEY (user_id)    REFERENCES bidder (id),
    CONSTRAINT fk_watch_auction FOREIGN KEY (auction_id) REFERENCES sesi_lelang (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
    id            INT            NOT NULL AUTO_INCREMENT,
    user_id       INT            NOT NULL,
    auction_id    INT            NULL,
    ntype         ENUM('bid_outbid','won','lost','escrow_opened','escrow_released','escrow_refunded','sniped_hold','extension') NOT NULL,
    payload_json  JSON           NULL,
    is_read       TINYINT(1)     NOT NULL DEFAULT 0,
    created_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_notif_user_unread (user_id, is_read, created_at),
    CONSTRAINT fk_notif_user    FOREIGN KEY (user_id)    REFERENCES bidder (id),
    CONSTRAINT fk_notif_auction FOREIGN KEY (auction_id) REFERENCES sesi_lelang (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS system_config (
    config_key    VARCHAR(64)    NOT NULL,
    value         VARCHAR(255)   NOT NULL,
    description   VARCHAR(255)   NULL,
    updated_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (config_key)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bid_history_archive (
    id            INT            NOT NULL,
    auction_id    INT            NOT NULL,
    bidder_id     INT            NOT NULL,
    amount        BIGINT         NOT NULL,
    created_at    DATETIME       NOT NULL,
    archived_at   DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS auction_events (
    id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    auction_id    INT             NOT NULL,
    event_type    VARCHAR(32)     NOT NULL,  -- 'started','bid','extended','settled','cancelled','expired'
    actor_id      INT             NULL,
    prev_status   VARCHAR(30)     NULL,
    new_status    VARCHAR(30)     NULL,
    detail_json   JSON            NULL,
    created_at    DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    KEY idx_auction_type (auction_id, event_type),
    KEY idx_created (created_at),
    CONSTRAINT fk_evt_auction FOREIGN KEY (auction_id) REFERENCES sesi_lelang (id),
    CONSTRAINT fk_evt_actor   FOREIGN KEY (actor_id)   REFERENCES bidder (id)
) ENGINE=InnoDB;

START TRANSACTION;

"""

print(f"Menyiapkan bcrypt hashes untuk akun demo ...")
password_hashes = {role: hash_password_once(pwd) for role, pwd in DEMO_PASSWORDS.items()}

print(f"Memulai pembuatan {OUTPUT_FILE} ...")
with gzip.open(OUTPUT_FILE, "wt", encoding="utf-8", compresslevel=6) as f:
    # 1. DDL
    f.write(schema_sql)
    print("[OK] DDL Schema             -> Ditulis")

    # 2. Master Data
    tulis_batch_insert(f, "kategori", ["id", "nama_kategori"], [
        (1, "Akun Game"), (2, "Utilitas"), (3, "Item Langka")
    ])
    tulis_batch_insert(f, "rarity", ["id", "nama_rarity"], rarity_data)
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
    tulis_batch_insert(
        f, "system_config",
        ["config_key", "value", "description"],
        system_config_data
    )

    # 3. 500K Seller
    tulis_batch_insert(
        f, "seller",
        ["id", "nama_seller", "kontak", "status_verifikasi", "rating"],
        gen_seller_rows()
    )

    # Siapkan item & sesi lebih dulu agar saldo_tertahan incumbent cocok tepat
    # dengan harga_saat_ini sesi 'Aktif', dan transaksi_escrow 1:1 dengan sesi 'Selesai'.
    item_rows, item_seller = build_item_rows()
    (
        sesi_rows,
        active_holds,
        riwayat_bid_rows,
        settled_sessions,
        settlement_ledger_rows,
        watcher_rows,
        notification_rows,
        auction_event_rows,
    ) = build_sesi_data(item_seller)

    # 4. 500K Bidder (dengan role, email unik, password_hash bcrypt, dan saldo_tertahan ter-rekonsiliasi)
    tulis_batch_insert(
        f, "bidder",
        ["id", "nama_bidder", "email", "password_hash", "role", "saldo_tersedia", "saldo_tertahan", "status_akun"],
        gen_bidder_rows(password_hashes, active_holds)
    )

    # 5. 50K Item, Item Variants (minimal), Kurasi, Sesi Lelang, dan Riwayat Bid (sampel untuk sesi 'Aktif')
    tulis_batch_insert(
        f, "item",
        ["id", "kode_item", "id_seller", "id_kategori", "id_platform", "id_rarity", "nama_item", "harga_dasar", "stok", "status"],
        item_rows
    )
    tulis_batch_insert(
        f, "item_variants",
        ["id", "item_id", "variant_key", "variant_value"],
        gen_item_variant_rows()
    )
    tulis_batch_insert(
        f, "kurasi_lot",
        ["id", "id_item", "id_jalur_penjualan", "status_kurasi", "status_lot", "catatan_kurator"],
        gen_kurasi_rows()
    )
    tulis_batch_insert(
        f, "sesi_lelang",
        ["id", "id_kurasi_lot", "waktu_mulai", "waktu_selesai", "kelipatan_bid", "harga_saat_ini", "id_pemenang_sementara", "status_sesi"],
        sesi_rows
    )
    tulis_batch_insert(
        f, "riwayat_bid",
        ["id", "id_sesi_lelang", "id_bidder", "nominal_bid", "waktu_bid"],
        riwayat_bid_rows
    )

    # 6. Transaksi Escrow (1:1 per sesi 'Selesai')
    tulis_batch_insert(
        f, "transaksi_escrow",
        [
            "id", "kode_transaksi", "id_sesi_lelang", "id_bidder",
            "id_metode_pembayaran", "id_jenis_pajak", "harga_terbentuk",
            "biaya_aplikasi", "nominal_pajak", "total_bayar_bidder",
            "dana_bersih_seller", "waktu_transaksi", "status_serah_terima",
            "catatan_transaksi"
        ],
        gen_transaksi_rows(settled_sessions)
    )

    # 7. Tabel pendukung alosaurus-wss (seed minimal, ter-rekonsiliasi dengan sesi 'Aktif')
    # Catatan: bid_history_archive sengaja dibiarkan kosong agar tidak bentrok PK id dengan riwayat_bid.
    tulis_batch_insert(
        f, "settlement_ledger",
        ["id", "escrow_id", "auction_id", "user_id", "delta", "type", "ref", "created_at"],
        settlement_ledger_rows
    )
    tulis_batch_insert(
        f, "auction_watchers",
        ["user_id", "auction_id", "created_at"],
        watcher_rows
    )
    tulis_batch_insert(
        f, "notifications",
        ["id", "user_id", "auction_id", "ntype", "payload_json", "is_read", "created_at"],
        notification_rows
    )
    tulis_batch_insert(
        f, "auction_events",
        ["id", "auction_id", "event_type", "actor_id", "prev_status", "new_status", "detail_json", "created_at"],
        auction_event_rows
    )

    f.write("COMMIT;\n")

print(f"\nSelesai! File tunggal berhasil dibuat: {OUTPUT_FILE}")
