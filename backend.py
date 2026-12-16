"""Penghubung UI <-> inti: akun, role, database, brankas, audit.
Semua pemeriksaan hak akses ada di SINI (satu tempat), bukan di UI."""
import hashlib, json, os, sqlite3, sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from cryptography.hazmat.primitives import serialization
import dataio, rules as R
from inti import sandi, kunci
from inti.audit import CatatanAudit
from inti.kunci import PasswordSalah
from inti.brankas import Brankas
from inti.enkripsi import DataRusak
from rules import BANK, DEPARTEMEN, JABATAN, STATUS, rupiah  # noqa: F401  (dipakai UI)

# ---- DATA DEMO (hanya untuk prototipe; hapus di produksi) ----
DEMO_VAULT_PW = "Vault#2026"
SERVICE_PW = os.environ.get("SISTEMGAJI_SERVICE_PW", DEMO_VAULT_PW)   # layanan slip karyawan
DEMO_USERS = [("admin", "admin123", "admin", 3), ("hrd", "hrd123", "hrd", 2),
              ("bendahara", "bendahara123", "bendahara", 4),
              ("pimpinan", "pimpinan123", "pimpinan", 5), ("karyawan", "karyawan123", "karyawan", 1)]
_REK = {"BCA": ["5550102145", "5550102251", "5550102378", "5550102490", "5550102512"],
        "Mandiri": ["1370012345678", "1370012345679", "1370012345680", "1370012345681", "1370012345682"]}[BANK]
DEMO_EMP = [
    dict(id=1, nama="Budi Santoso", dept="Keuangan", jabatan="Staf", tgl="2022-01-24", status="Tetap",
         nik="3578012503900001", npwp="123456789012345", rek=_REK[0],
         v=dict(gaji_pokok=5600000, lembur=339884, tunj_jabatan=1800000, uang_makan=260000, tunj_lain=150000,
                pot_absen=20000, pot_terlambat=15600, pph21=25000)),
    dict(id=2, nama="Siti Rahma", dept="HRD", jabatan="Manajer", tgl="2019-03-11", status="Tetap",
         nik="3578014507880002", npwp="", rek=_REK[1],
         v=dict(gaji_pokok=11000000, lembur=0, tunj_jabatan=2500000, uang_makan=300000, tunj_lain=0,
                pot_absen=0, pot_terlambat=0, pph21=450000)),
    dict(id=3, nama="Andi Wijaya", dept="IT", jabatan="IT Support", tgl="2021-07-05", status="Tetap",
         nik="3578010912920003", npwp="", rek=_REK[2],
         v=dict(gaji_pokok=7500000, lembur=520000, tunj_jabatan=800000, uang_makan=260000, tunj_lain=0,
                pot_absen=0, pot_terlambat=0, pph21=200000)),
    dict(id=4, nama="Dewi Lestari", dept="Keuangan", jabatan="Bendahara", tgl="2018-09-17", status="Tetap",
         nik="3578015508850004", npwp="", rek=_REK[3],
         v=dict(gaji_pokok=12000000, lembur=0, tunj_jabatan=2500000, uang_makan=300000, tunj_lain=0,
                pot_absen=0, pot_terlambat=0, pph21=600000)),
    dict(id=5, nama="Rudi Hartono", dept="Direksi", jabatan="Direktur", tgl="2015-02-02", status="Tetap",
         nik="3578010101750005", npwp="", rek=_REK[4],
         v=dict(gaji_pokok=25000000, lembur=0, tunj_jabatan=6000000, uang_makan=0, tunj_lain=0,
                pot_absen=0, pot_terlambat=0, pph21=1500000)),
]

ROLE_NAMES = {"admin": "Admin IT", "hrd": "HRD", "bendahara": "Bendahara",
              "pimpinan": "Pimpinan", "karyawan": "Karyawan"}
MENU = {"admin": ["home", "akun", "audit"],
        "hrd": ["home", "data", "gaji", "impor", "enkripsi"],
        "bendahara": ["home", "data", "gaji", "impor", "enkripsi", "dekripsi", "terbit"],
        "pimpinan": ["home", "data", "dekripsi", "audit"],
        "karyawan": ["home", "slip"]}
PERMS = {"data": {"hrd", "bendahara", "pimpinan"}, "data_edit": {"hrd", "bendahara"},
         "impor": {"hrd", "bendahara"}, "enkripsi": {"hrd", "bendahara"},
         "cipher": {"hrd", "bendahara", "pimpinan"}, "dekripsi": {"bendahara", "pimpinan"},
         "terbit": {"bendahara"}, "audit": {"admin", "pimpinan"}, "akun": {"admin"}, "slip": {"karyawan"}}


def data_dir() -> Path:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) \
        else Path(__file__).resolve().parent
    return base / "data_rsa"


@dataclass
class Session:
    user: str
    nama: str
    role: str
    emp_id: int

    @property
    def role_name(self): return ROLE_NAMES[self.role]


def _payload(eid, periode, slip) -> bytes:
    """Isi slip yang ditandatangani (kanonik)."""
    return json.dumps({"emp": eid, "periode": periode, "pendapatan": slip["pendapatan"],
                       "potongan": slip["potongan"], "bersih": R.totals(slip)[2]},
                      sort_keys=True, ensure_ascii=False).encode()


class Backend:
    def __init__(self, path=None):
        self.dir = Path(path) if path else data_dir()
        (self.dir / "keys").mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.dir / "gaji_rsa.db")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw_hash TEXT NOT NULL,
                role TEXT NOT NULL, emp_id INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS employees(id INTEGER PRIMARY KEY, nama TEXT NOT NULL,
                dept TEXT NOT NULL, jabatan TEXT NOT NULL, tgl_mulai TEXT NOT NULL, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS profile(emp_id INTEGER PRIMARY KEY, blob BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS payroll(emp_id INTEGER NOT NULL, periode TEXT NOT NULL,
                blob BLOB NOT NULL, status TEXT NOT NULL DEFAULT 'draft', sig BLOB, tgl_terbit TEXT,
                PRIMARY KEY(emp_id, periode));""")
        self.catatan = CatatanAudit(self.db)
        self.brankas = Brankas(self.dir / "keys")
        self.st_prof, self.st_pay = {}, {}     # antrean enkripsi: HANYA di memori, tidak pernah ke disk

    # ================= seed demo =================
    def needs_seed(self) -> bool:
        return (not self.brankas.siap() or
                self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0)

    def seed(self):
        if not self.brankas.siap():
            if self.db.execute("SELECT COUNT(*) FROM employees").fetchone()[0]:
                raise RuntimeError("File kunci hilang. Pulihkan dari backup; data tidak ditimpa.")
            self.brankas.siapkan(DEMO_VAULT_PW)
        for u, p, role, emp in DEMO_USERS:
            self.db.execute("INSERT OR IGNORE INTO users VALUES(?,?,?,?)", (u, sandi.buat_hash(p), role, emp))
        periods = [R.periode_prev(), R.periode_now()]
        for e in DEMO_EMP:
            self.db.execute("INSERT OR IGNORE INTO employees VALUES(?,?,?,?,?,?)",
                            (e["id"], e["nama"], e["dept"], e["jabatan"], e["tgl"], e["status"]))
            self._store_prof(e["id"], {"nik": e["nik"], "npwp": e["npwp"], "bank": BANK,
                                       "no_rek": e["rek"], "nama_rek": e["nama"]})
            for p in periods:
                self._store_pay(e["id"], p, R.build_slip(e["v"]))
        self.brankas.buka(DEMO_VAULT_PW)
        try:
            for p in periods:
                self._sign_period(p)
        finally:
            self.brankas.kunci()
        self.db.commit()
        self.catatan.catat("system", "SEED_DEMO")

    # ================= util =================
    def _need(self, s, perm):
        if s.role not in PERMS[perm]:
            self.catatan.catat(s.user, "AKSES_DITOLAK", perm)
            raise PermissionError("AKSES DITOLAK UNTUK ROLE INI")

    def _store_prof(self, eid, d):
        self.db.execute("INSERT OR REPLACE INTO profile VALUES(?,?)",
                        (eid, self.brankas.enkripsi(f"prof:{eid}", d)))

    def _store_pay(self, eid, periode, slip):
        self.db.execute("INSERT OR REPLACE INTO payroll(emp_id,periode,blob,status,sig,tgl_terbit) "
                        "VALUES(?,?,?,'draft',NULL,NULL)",
                        (eid, periode, self.brankas.enkripsi(f"pay:{eid}:{periode}", slip)))

    def _dec_prof(self, eid):
        r = self.db.execute("SELECT blob FROM profile WHERE emp_id=?", (eid,)).fetchone()
        return self.brankas.dekripsi(f"prof:{eid}", r[0]) if r else None

    def _dec_pay(self, eid, periode):
        r = self.db.execute("SELECT blob FROM payroll WHERE emp_id=? AND periode=?", (eid, periode)).fetchone()
        return self.brankas.dekripsi(f"pay:{eid}:{periode}", r[0]) if r else None

    def _safe(self, fn, *a):
        try:
            return fn(*a)
        except DataRusak:
            return False

    def _unlock(self, s, pw):
        try:
            self.brankas.buka(pw)
        except PasswordSalah:
            self.catatan.catat(s.user, "UNLOCK_GAGAL")
            raise

    def _sign_period(self, periode) -> int:
        """Vault HARUS sedang terbuka. Menandatangani semua slip draft pada periode."""
        n = 0
        for (eid,) in self.db.execute("SELECT emp_id FROM payroll WHERE periode=? AND status='draft'",
                                      (periode,)).fetchall():
            slip = self._dec_pay(eid, periode)
            sig = self.brankas.tanda_tangani(_payload(eid, periode, slip))
            self.db.execute("UPDATE payroll SET status='terbit', sig=?, tgl_terbit=? WHERE emp_id=? AND periode=?",
                            (sig, datetime.now().strftime("%Y-%m-%d %H:%M"), eid, periode))
            n += 1
        self.db.commit()
        return n

    @staticmethod
    def describe(blob: bytes):
        return str(len(blob) // 384), blob.hex(), len(blob)    # 384 byte = 1 blok RSA-3072

    # ================= sesi =================
    def login(self, username, password):
        u = username.strip().lower()
        r = self.db.execute("SELECT pw_hash, role, emp_id FROM users WHERE username=?", (u,)).fetchone()
        if not r or not sandi.cocok(r[0], password):
            self.catatan.catat(u or "?", "LOGIN_GAGAL")
            return None
        nama = self.db.execute("SELECT nama FROM employees WHERE id=?", (r[2],)).fetchone()[0]
        self.catatan.catat(u, "LOGIN")
        return Session(u, nama, r[1], r[2])

    def logout(self, s):
        self.brankas.kunci()
        self.st_prof.clear(); self.st_pay.clear()
        self.catatan.catat(s.user, "LOGOUT")

    # ================= karyawan & input =================
    def employees(self, s):
        self._need(s, "data")
        out = []
        for r in self.db.execute("""SELECT e.id,e.nama,e.dept,e.jabatan,e.tgl_mulai,e.status, p.emp_id IS NOT NULL
                FROM employees e LEFT JOIN profile p ON p.emp_id=e.id ORDER BY e.id""").fetchall():
            st = "MENUNGGU" if r[0] in self.st_prof else ("ENC" if r[6] else "NONE")
            out.append(tuple(r[:6]) + (st,))
        return out

    def stage_employee(self, s, eid, f: dict):
        """Data profil disimpan; data pribadi (NIK, NPWP, rekening) ditahan di memori sampai dienkripsi."""
        self._need(s, "data_edit")
        core = R.validate_profile(f)
        given = any(str(f.get(k, "")).strip() for k in ("nik", "npwp", "no_rek", "nama_rek"))
        has_prof = eid is not None and self.db.execute("SELECT 1 FROM profile WHERE emp_id=?", (eid,)).fetchone()
        if eid is not None and not self.db.execute("SELECT 1 FROM employees WHERE id=?", (eid,)).fetchone():
            raise ValueError("ID KARYAWAN TIDAK ADA")
        sens = R.validate_sensitive(f, core["nama"]) if (given or not has_prof) else None
        if eid is None:
            eid = self.db.execute("SELECT COALESCE(MAX(id),0)+1 FROM employees").fetchone()[0]
            self.db.execute("INSERT INTO employees VALUES(?,?,?,?,?,?)",
                            (eid, core["nama"], core["dept"], core["jabatan"], core["tgl"], core["status"]))
        else:
            self.db.execute("UPDATE employees SET nama=?,dept=?,jabatan=?,tgl_mulai=?,status=? WHERE id=?",
                            (core["nama"], core["dept"], core["jabatan"], core["tgl"], core["status"], eid))
        self.db.commit()
        if sens:
            self.st_prof[eid] = sens
        self.catatan.catat(s.user, "INPUT_KARYAWAN", f"emp={eid}")
        return eid

    def stage_pay(self, s, eid, periode, vals: dict, bpjs=True):
        self._need(s, "data_edit")
        if not self.db.execute("SELECT 1 FROM employees WHERE id=?", (eid,)).fetchone():
            raise ValueError("ID KARYAWAN TIDAK ADA")
        per = R.norm_periode(periode)
        slip = R.build_slip(R.validate_amounts(vals), bpjs)
        if R.totals(slip)[2] < 0:
            raise ValueError("POTONGAN MELEBIHI PENDAPATAN")
        self.st_pay[(eid, per)] = slip
        self.catatan.catat(s.user, "INPUT_GAJI", f"emp={eid} {per}")
        return R.totals(slip)

    def pending(self) -> int:
        return len(self.st_prof) + len(self.st_pay)

    def pay_rows(self, s, periode):
        self._need(s, "data")
        out = []
        for eid, nama in self.db.execute("SELECT id,nama FROM employees ORDER BY id").fetchall():
            r = self.db.execute("SELECT status,tgl_terbit FROM payroll WHERE emp_id=? AND periode=?",
                                (eid, periode)).fetchone()
            st = ("MENUNGGU ENKRIPSI" if (eid, periode) in self.st_pay else
                  ("TERBIT" if r and r[0] == "terbit" else "DRAFT" if r else "BELUM ADA"))
            out.append((eid, nama, st, (r[1] if r and r[1] else "-")))
        return out

    # ================= import =================
    def _clean_import(self, raw: dict):
        eid = raw.get("id", "").strip()
        eid = int(eid) if eid.isdigit() else (None if not eid else self._bad("ID HARUS ANGKA ATAU KOSONG"))
        old = None
        if eid is not None:
            old = self.db.execute("SELECT nama,dept,jabatan,tgl_mulai,status FROM employees WHERE id=?", (eid,)).fetchone()
            if not old:
                raise ValueError("ID TIDAK DITEMUKAN (KOSONGKAN ID UNTUK KARYAWAN BARU)")
        pick_ = lambda k, i: raw.get(k, "").strip() or (old[i] if old else "")
        f = {"nama": pick_("nama", 0), "dept": pick_("departemen", 1), "jabatan": pick_("jabatan", 2),
             "tgl": pick_("tgl_mulai", 3), "status": pick_("status", 4), "nik": raw.get("nik", ""),
             "npwp": raw.get("npwp", ""), "no_rek": raw.get("no_rekening", ""), "nama_rek": raw.get("nama_rekening", "")}
        R.validate_profile(f)
        has_prof = eid is not None and self.db.execute("SELECT 1 FROM profile WHERE emp_id=?", (eid,)).fetchone()
        if any(str(f[k]).strip() for k in ("nik", "npwp", "no_rek", "nama_rek")) or not has_prof:
            R.validate_sensitive(f, f["nama"])
        pay = None
        if raw.get("periode", "").strip() or any(raw.get(k, "").strip() for k in R.AMOUNT_KEYS):
            per = R.norm_periode(raw.get("periode", ""))
            vals = R.validate_amounts({k: raw.get(k, "") for k in R.AMOUNT_KEYS})
            if R.totals(R.build_slip(vals))[2] < 0:
                raise ValueError("POTONGAN MELEBIHI PENDAPATAN")
            pay = (per, vals)
        return {"id": eid, "f": f, "pay": pay}

    @staticmethod
    def _bad(msg): raise ValueError(msg)

    def import_preview(self, s, path):
        """Return list of (baris, clean|None, error, raw). Tidak mengubah data apa pun."""
        self._need(s, "impor")
        out = []
        for i, raw in enumerate(dataio.read_table(path), start=2):
            try:
                out.append((i, self._clean_import(raw), "", raw))
            except ValueError as e:
                out.append((i, None, str(e), raw))
        return out

    def import_commit(self, s, results) -> int:
        self._need(s, "impor")
        if not results or any(r[1] is None for r in results):
            raise ValueError("MASIH ADA BARIS YANG SALAH; PERBAIKI FILE DULU")
        n = 0
        for _, c, _, _ in results:
            eid = self.stage_employee(s, c["id"], c["f"])
            if c["pay"]:
                self.stage_pay(s, eid, c["pay"][0], c["pay"][1])
            n += 1
        self.catatan.catat(s.user, "IMPORT", f"baris={n}")
        return n

    # ================= enkripsi =================
    def key_info(self):
        pub = kunci.muat_publik(self.brankas.folder)
        der = pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        return pub.key_size, pub.public_numbers().e, hashlib.sha256(der).hexdigest()[:16].upper()

    def encrypt_all(self, s):
        self._need(s, "enkripsi")
        if not self.pending():
            raise ValueError("TIDAK ADA DATA MENUNGGU ENKRIPSI")
        n = self.pending()
        for eid, d in list(self.st_prof.items()):
            self._store_prof(eid, d)
        for (eid, per), slip in list(self.st_pay.items()):
            self._store_pay(eid, per, slip)       # slip yang sudah terbit kembali ke draft
        self.db.commit()
        self.st_prof.clear(); self.st_pay.clear()
        self.catatan.catat(s.user, "ENKRIPSI", f"jumlah={n}")
        return n

    def cipher_rows(self, s, periode):
        self._need(s, "cipher")
        out = []
        for eid, nama in self.db.execute("SELECT id,nama FROM employees ORDER BY id").fetchall():
            for jenis, per, st_staged, sql, args in (
                    ("Data pribadi", "-", eid in self.st_prof, "SELECT blob,'draft' FROM profile WHERE emp_id=?", (eid,)),
                    ("Gaji", periode, (eid, periode) in self.st_pay,
                     "SELECT blob,status FROM payroll WHERE emp_id=? AND periode=?", (eid, periode))):
                r = self.db.execute(sql, args).fetchone()
                st = "MENUNGGU" if st_staged else ("TERBIT" if r and r[1] == "terbit" else "TERENKRIPSI" if r else "BELUM ADA")
                nn, ct, size = self.describe(r[0]) if r else ("-", "-", 0)
                out.append((eid, nama, jenis, per, st, nn, ct, size))
        return out

    # ================= dekripsi (private key dibuka sesaat) =================
    def _collect(self, periode):
        rows = []
        for eid, nama, dept, jab in self.db.execute("SELECT id,nama,dept,jabatan FROM employees ORDER BY id").fetchall():
            st = self.db.execute("SELECT status FROM payroll WHERE emp_id=? AND periode=?", (eid, periode)).fetchone()
            rows.append({"id": eid, "nama": nama, "dept": dept, "jabatan": jab,
                         "prof": self._safe(self._dec_prof, eid), "slip": self._safe(self._dec_pay, eid, periode),
                         "status": (st[0] if st else None)})
        return rows

    def decrypt_all(self, s, vault_pw, periode):
        self._need(s, "dekripsi")
        try:
            self._unlock(s, vault_pw)
            rows = self._collect(R.norm_periode(periode))
            self.catatan.catat(s.user, "DEKRIPSI", f"{periode} jumlah={len(rows)}")
            return rows
        finally:
            self.brankas.kunci()

    # ================= terbit & ekspor (Bendahara) =================
    def publish(self, s, periode, vault_pw) -> int:
        self._need(s, "terbit")
        per = R.norm_periode(periode)
        try:
            self._unlock(s, vault_pw)
            n = self._sign_period(per)
        except DataRusak:
            raise ValueError("DATA RUSAK") from None
        finally:
            self.brankas.kunci()
        if n == 0:
            raise ValueError("TIDAK ADA SLIP DRAFT PADA PERIODE INI")
        self.catatan.catat(s.user, "TERBIT", f"{per} jumlah={n}")
        return n

    def export_rekap(self, s, path, periode, vault_pw) -> int:
        self._need(s, "terbit")
        per = R.norm_periode(periode)
        try:
            self._unlock(s, vault_pw)
            rows = [r for r in self._collect(per) if r["slip"]]
        finally:
            self.brankas.kunci()
        if not rows:
            raise ValueError("TIDAK ADA DATA GAJI PADA PERIODE INI")
        data = []
        for r in rows:
            a, b, n = R.totals(r["slip"])
            data.append([R.kode(r["id"]), r["nama"], r["dept"], r["jabatan"], per, a, b, n, r["status"] or "-"])
        dataio.write_table(path, ["kode", "nama", "departemen", "jabatan", "periode", "total_pendapatan",
                                  "total_potongan", "gaji_bersih", "status_slip"], data, ("kode",))
        self.catatan.catat(s.user, "EKSPOR_REKAP", f"{per} baris={len(data)}")
        return len(data)

    def export_transfer(self, s, path, periode, vault_pw) -> int:
        self._need(s, "terbit")
        per = R.norm_periode(periode)
        try:
            self._unlock(s, vault_pw)
            rows = [r for r in self._collect(per) if r["slip"] and r["prof"] and r["status"] == "terbit"]
        finally:
            self.brankas.kunci()
        if not rows:
            raise ValueError("BELUM ADA SLIP TERBIT PADA PERIODE INI")
        data = [[r["prof"]["bank"], r["prof"]["no_rek"], r["prof"]["nama_rek"], R.totals(r["slip"])[2],
                 f"GAJI {per} {R.kode(r['id'])}"] for r in rows]
        dataio.write_table(path, ["bank", "no_rekening", "nama_penerima", "nominal", "berita"], data, ("no_rekening",))
        self.catatan.catat(s.user, "EKSPOR_TRANSFER", f"{per} baris={len(data)}")
        return len(data)

    def export_audit(self, s, path) -> int:
        self._need(s, "audit")
        rows = [list(r) for r in self.db.execute("SELECT ts,user,action,detail FROM audit_log ORDER BY id")]
        dataio.write_table(path, ["waktu", "user", "aksi", "detail"], rows)
        self.catatan.catat(s.user, "EKSPOR_AUDIT", f"baris={len(rows)}")
        return len(rows)

    # ================= slip karyawan (satu-satunya titik otorisasi) =================
    def slip_periods(self, s):
        self._need(s, "slip")
        return [r[0] for r in self.db.execute(
            "SELECT periode FROM payroll WHERE emp_id=? AND status='terbit' ORDER BY periode DESC", (s.emp_id,))]

    def read_slip(self, s, eid, periode):
        self._need(s, "slip")
        if eid != s.emp_id:
            self.catatan.catat(s.user, "AKSES_DITOLAK", f"slip emp={eid}")
            raise PermissionError("HANYA BOLEH MELIHAT SLIP SENDIRI")
        r = self.db.execute("SELECT status,sig,tgl_terbit FROM payroll WHERE emp_id=? AND periode=?",
                            (eid, periode)).fetchone()
        if not r or r[0] != "terbit":
            raise LookupError("SLIP BELUM DITERBITKAN")
        try:
            self.brankas.buka(SERVICE_PW)         # DEMO: di produksi dijalankan layanan server
            slip, prof = self._dec_pay(eid, periode), self._dec_prof(eid)
        except DataRusak:
            raise ValueError("DATA SLIP RUSAK") from None
        finally:
            self.brankas.kunci()
        e = self.db.execute("SELECT nama,dept,jabatan,tgl_mulai,status FROM employees WHERE id=?", (eid,)).fetchone()
        self.catatan.catat(s.user, "LIHAT_SLIP", periode)
        return {"kode": R.kode(eid), "nama": e[0], "dept": e[1], "jabatan": e[2], "tgl_mulai": e[3],
                "status": e[4], "periode": periode, "pendapatan": slip["pendapatan"], "potongan": slip["potongan"],
                "bank": prof["bank"], "no_rek": prof["no_rek"], "nama_rek": prof["nama_rek"], "nik": prof["nik"],
                "tgl_terbit": r[2], "sig": r[1].hex(),
                "valid": self.brankas.verifikasi(_payload(eid, periode, slip), r[1])}

    # ================= admin =================
    def users(self, s):
        self._need(s, "akun")
        return self.db.execute("""SELECT u.username,u.role,e.nama,u.emp_id FROM users u
            JOIN employees e ON e.id=u.emp_id ORDER BY u.rowid""").fetchall()

    def backup(self, s):
        self._need(s, "akun")
        d = self.dir / "backup"; d.mkdir(exist_ok=True)
        f = d / f"gaji_{datetime.now():%Y%m%d_%H%M%S}.db"
        c = sqlite3.connect(f); self.db.backup(c); c.close()
        self.catatan.catat(s.user, "BACKUP", f.name)
        return f

    def audit_rows(self, s, limit=60):
        self._need(s, "audit")
        return self.db.execute("SELECT ts,user,action,detail FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def stats(self, s):
        q = lambda sql, *a: self.db.execute(sql, a).fetchone()[0]
        n, per = q("SELECT COUNT(*) FROM employees"), R.periode_now()
        ok, _ = self.catatan.periksa_rantai()
        chain = "UTUH" if ok else "RUSAK"
        draft = q("SELECT COUNT(*) FROM payroll WHERE periode=? AND status='draft'", per)
        terbit = q("SELECT COUNT(*) FROM payroll WHERE periode=? AND status='terbit'", per)
        if s.role == "admin":
            return [("Akun aktif", q("SELECT COUNT(*) FROM users")), ("Log audit", q("SELECT COUNT(*) FROM audit_log")),
                    ("Rantai audit", chain), ("Karyawan", n)]
        if s.role == "hrd":
            return [("Karyawan", n), ("Menunggu enkripsi", self.pending()), ("Periode aktif", per),
                    ("Gaji periode ini", f"{draft + terbit}/{n}")]
        if s.role == "bendahara":
            return [("Menunggu enkripsi", self.pending()), ("Slip draft", draft), ("Slip terbit", terbit), ("Periode aktif", per)]
        if s.role == "pimpinan":
            return [("Karyawan", n), ("Slip terbit", terbit), ("Rantai audit", chain), ("Periode aktif", per)]
        e = self.db.execute("SELECT dept,jabatan FROM employees WHERE id=?", (s.emp_id,)).fetchone()
        last = self.slip_periods(s)
        return [("Nama", s.nama), ("Jabatan", e[1]), ("Departemen", e[0]), ("Slip terakhir", last[0] if last else "-")]
