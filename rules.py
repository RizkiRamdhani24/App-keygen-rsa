"""Aturan data, validasi, dan hitungan gaji. Tanpa dependensi lain (mudah diuji)."""
import os, re
from datetime import date, datetime

COMPANY = {"nama": "PT Contoh Sejahtera Abadi",
           "alamat": ["Jl. Jenderal Sudirman No. 1", "Jakarta, Indonesia"]}
BANKS = {"BCA": 10, "Mandiri": 13}                      # panjang nomor rekening
BANK = os.environ.get("SISTEMGAJI_BANK", "BCA")         # perusahaan menggaji lewat 1 bank
if BANK not in BANKS:
    BANK = "BCA"
DEPARTEMEN = ["Direksi", "Keuangan", "HRD", "IT", "Operasional", "Pemasaran", "Administrasi"]
JABATAN = ["Direktur", "Manajer", "Supervisor", "Staf", "Staf Senior", "Bendahara", "IT Support"]
STATUS = ["Tetap", "Kontrak", "Percobaan"]
PENDAPATAN = [("gaji_pokok", "Gaji Pokok"), ("lembur", "Lembur"), ("tunj_jabatan", "Tunjangan Jabatan"),
              ("uang_makan", "Uang Makan"), ("tunj_lain", "Tunjangan Lain")]
POTONGAN = [("pot_absen", "Potongan Absen"), ("pot_terlambat", "Potongan Datang Terlambat"),
            ("pph21", "Potongan Pajak PPh21")]
BPJS = [("Potongan BPJS Kesehatan", 0.01), ("Potongan BPJS TK JHT", 0.02), ("Potongan BPJS TK JP", 0.01)]
AMOUNT_KEYS = [k for k, _ in PENDAPATAN + POTONGAN]


def kode(eid: int) -> str: return f"KRY{int(eid):04d}"
def num(n) -> str: return f"{int(n):,}".replace(",", ".")
def rupiah(n) -> str: return "Rp" + num(n)
def digits(v) -> str: return re.sub(r"[\s.\-]", "", str(v or ""))


def periode_options(n=12):
    y, m, out = date.today().year, date.today().month, []
    for _ in range(n):
        out.append(f"{y}/{m:02d}")
        m -= 1
        if m == 0:
            m, y = 12, y - 1
    return out


def periode_now() -> str: return periode_options(1)[0]
def periode_prev() -> str: return periode_options(2)[1]


def norm_periode(v) -> str:
    m = re.fullmatch(r"(\d{4})[/-](\d{1,2})", str(v).strip())
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ValueError("PERIODE HARUS FORMAT YYYY/MM")
    return f"{m.group(1)}/{int(m.group(2)):02d}"


def norm_date(v) -> str:
    if isinstance(v, date):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    for f in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError("TANGGAL MULAI TIDAK VALID (GUNAKAN YYYY-MM-DD)")


def pick(v, options, label):
    s = str(v).strip().lower()
    for o in options:
        if o.lower() == s:
            return o
    raise ValueError(f"{label.upper()} HARUS DIPILIH DARI DAFTAR")


def validate_profile(f: dict) -> dict:
    nama = str(f.get("nama", "")).strip()
    if not nama or len(nama) > 80:
        raise ValueError("NAMA WAJIB DIISI (MAKS 80 KARAKTER)")
    return {"nama": nama, "dept": pick(f.get("dept", ""), DEPARTEMEN, "departemen"),
            "jabatan": pick(f.get("jabatan", ""), JABATAN, "jabatan"),
            "tgl": norm_date(f.get("tgl", "")), "status": pick(f.get("status", ""), STATUS, "status")}


def validate_sensitive(f: dict, nama: str) -> dict:
    nik, npwp, rek = digits(f.get("nik")), digits(f.get("npwp")), digits(f.get("no_rek"))
    if not re.fullmatch(r"\d{16}", nik):
        raise ValueError("NIK HARUS 16 DIGIT (FORMAT KOLOM SEBAGAI TEKS DI EXCEL)")
    if npwp and not re.fullmatch(r"\d{15,16}", npwp):
        raise ValueError("NPWP HARUS 15 ATAU 16 DIGIT")
    if not re.fullmatch(r"\d{%d}" % BANKS[BANK], rek):
        raise ValueError(f"NO. REKENING {BANK.upper()} HARUS {BANKS[BANK]} DIGIT")
    return {"nik": nik, "npwp": npwp, "bank": BANK, "no_rek": rek,
            "nama_rek": str(f.get("nama_rek", "")).strip() or nama}


def to_amount(v) -> int:
    s = re.sub(r"\s", "", str(v if v is not None else "")) or "0"
    m = re.fullmatch(r"(\d+|\d{1,3}([.,])\d{3}(?:\2\d{3})*)(?:[.,]0{1,2})?", s)
    if not m:
        raise ValueError("NOMINAL HARUS ANGKA BULAT >= 0")
    return int(re.sub(r"[.,]", "", m.group(1)))


def validate_amounts(d: dict) -> dict:
    out = {k: to_amount(d.get(k)) for k in AMOUNT_KEYS}
    if out["gaji_pokok"] <= 0:
        raise ValueError("GAJI POKOK WAJIB DIISI")
    return out


def build_slip(vals: dict, bpjs: bool = True) -> dict:
    pend = [[lbl, vals[k]] for k, lbl in PENDAPATAN if vals[k] or k == "gaji_pokok"]
    pot = [[lbl, vals[k]] for k, lbl in POTONGAN[:2] if vals[k]]
    if bpjs:
        pot += [[lbl, round(vals["gaji_pokok"] * r)] for lbl, r in BPJS]
    if vals["pph21"]:
        pot.append([POTONGAN[2][1], vals["pph21"]])
    return {"pendapatan": pend, "potongan": pot}


def totals(slip: dict):
    a, b = sum(v for _, v in slip["pendapatan"]), sum(v for _, v in slip["potongan"])
    return a, b, a - b


def mask_nik(s: str) -> str: return s[:4] + "*" * 8 + s[-4:] if len(s) >= 12 else "*" * len(s)
def mask_rek(s: str) -> str: return s[:4] + "*" * max(0, len(s) - 7) + s[-3:] if len(s) > 7 else "*" * len(s)
