import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
import rules as R
from backend import Backend, DEMO_VAULT_PW
from inti.kunci import PasswordSalah

PER = R.periode_now()
VALS = dict(gaji_pokok="7.654.321", lembur=0, tunj_jabatan=800000, uang_makan=0, tunj_lain=0,
            pot_absen=0, pot_terlambat=0, pph21=200000)
NEW = dict(nama="Maya Putri", dept="HRD", jabatan="Staf", tgl="2024-03-01", status="Kontrak",
           nik="3578016001000009", npwp="", no_rek="5550109999", nama_rek="")


@pytest.fixture(scope="module")
def be(tmp_path_factory):
    b = Backend(tmp_path_factory.mktemp("d")); b.seed(); return b


def sess(be, u):
    s = be.login(u, u + "123"); assert s; return s


def test_wrong_login(be):
    assert be.login("karyawan", "salah") is None and be.login("tidakada", "x") is None

def test_karyawan_denied_everything_except_own_slip(be):
    s = sess(be, "karyawan")
    for call in (lambda: be.stage_pay(s, 1, PER, VALS), lambda: be.encrypt_all(s), lambda: be.employees(s),
                 lambda: be.decrypt_all(s, DEMO_VAULT_PW, PER), lambda: be.publish(s, PER, DEMO_VAULT_PW),
                 lambda: be.audit_rows(s), lambda: be.cipher_rows(s, PER)):
        with pytest.raises(PermissionError): call()
    d = be.read_slip(s, 1, PER)
    assert d["nama"] == "Budi Santoso" and d["valid"] and R.totals(d)[2] == 7865284   # sama dgn contoh slip
    with pytest.raises(PermissionError): be.read_slip(s, 2, PER)

def test_hrd_flow_and_no_plaintext_on_disk(be):
    s = sess(be, "hrd")
    with pytest.raises(ValueError): be.stage_employee(s, None, {**NEW, "jabatan": "Jabatan Ngarang"})
    with pytest.raises(ValueError): be.stage_employee(s, None, {**NEW, "nik": "123"})
    with pytest.raises(ValueError): be.stage_employee(s, None, {**NEW, "no_rek": "12345"})
    eid = be.stage_employee(s, None, NEW)
    be.stage_pay(s, eid, PER, VALS)
    assert be.pending() == 2
    for needle in (b"3578016001000009", b"5550109999", b"7654321"):
        assert needle not in (be.dir / "gaji_rsa.db").read_bytes()        # belum ada di disk
    assert be.encrypt_all(s) == 2 and be.pending() == 0
    for needle in (b"3578016001000009", b"5550109999", b"7654321"):
        assert needle not in (be.dir / "gaji_rsa.db").read_bytes()        # setelah enkripsi pun tidak terbaca
    with pytest.raises(PermissionError): be.decrypt_all(s, DEMO_VAULT_PW, PER)
    with pytest.raises(PermissionError): be.publish(s, PER, DEMO_VAULT_PW)

def test_logout_clears_queue(be):
    s = sess(be, "hrd")
    be.stage_pay(s, 1, PER, VALS); assert be.pending() == 1
    be.logout(s); assert be.pending() == 0

def test_bendahara_decrypt_publish_autolock(be):
    s = sess(be, "bendahara")
    rows = be.decrypt_all(s, DEMO_VAULT_PW, PER)
    new = next(r for r in rows if r["nama"] == "Maya Putri")
    assert new["prof"]["no_rek"] == "5550109999" and new["slip"]["pendapatan"][0][1] == 7654321
    assert not be.brankas.terbuka
    with pytest.raises(PasswordSalah): be.decrypt_all(s, "salahsalah", PER)
    assert be.publish(s, PER, DEMO_VAULT_PW) == 1 and not be.brankas.terbuka   # hanya slip draft baru
    with pytest.raises(ValueError): be.publish(s, PER, DEMO_VAULT_PW)

def test_edit_after_publish_resets_to_draft(be):
    s = sess(be, "hrd")
    be.stage_pay(s, 1, PER, {**VALS, "gaji_pokok": "9000000"}); be.encrypt_all(s)
    assert dict((r[0], r[2]) for r in be.pay_rows(s, PER))[1] == "DRAFT"
    k = sess(be, "karyawan")
    with pytest.raises(LookupError): be.read_slip(k, 1, PER)             # belum terbit ulang

def test_tampered_slip_detected(be):
    b = sess(be, "bendahara"); be.publish(b, PER, DEMO_VAULT_PW)
    k = sess(be, "karyawan"); assert be.read_slip(k, 1, PER)["valid"]
    be.db.execute("UPDATE payroll SET sig=? WHERE emp_id=1 AND periode=?", (b"\x00" * 384, PER)); be.db.commit()
    assert be.read_slip(k, 1, PER)["valid"] is False

def test_pimpinan_read_only(be):
    s = sess(be, "pimpinan")
    assert be.decrypt_all(s, DEMO_VAULT_PW, PER) and be.cipher_rows(s, PER)
    for call in (lambda: be.encrypt_all(s), lambda: be.stage_pay(s, 1, PER, VALS),
                 lambda: be.publish(s, PER, DEMO_VAULT_PW), lambda: be.import_preview(s, "x.csv")):
        with pytest.raises(PermissionError): call()

def test_admin_no_salary_access(be, tmp_path):
    s = sess(be, "admin")
    assert be.users(s) and be.backup(s).exists() and be.export_audit(s, tmp_path / "a.csv") > 0
    for call in (lambda: be.decrypt_all(s, DEMO_VAULT_PW, PER), lambda: be.cipher_rows(s, PER), lambda: be.employees(s)):
        with pytest.raises(PermissionError): call()

def test_audit_chain_intact(be):
    assert be.catatan.periksa_rantai() == (True, None)
