import csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
import dataio, rules as R
from backend import Backend, DEMO_VAULT_PW

PER = R.periode_now()


@pytest.fixture(scope="module")
def be(tmp_path_factory):
    b = Backend(tmp_path_factory.mktemp("d")); b.seed(); return b


def S(be, u): return be.login(u, u + "123")


def row(**kw):
    base = dict(zip(dataio.HEADERS, dataio.EXAMPLE)); base.update(kw)
    base["no_rekening"] = {"BCA": "5550100001", "Mandiri": "1370012345600"}[R.BANK]; base.update({k: v for k, v in kw.items()})
    return [base[h] for h in dataio.HEADERS]


def write_csv(path, rows, delim=";"):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=delim); w.writerow(dataio.HEADERS); w.writerows(rows)


@pytest.mark.parametrize("ext", [".csv", ".xlsx"])
def test_template_roundtrip_and_import(be, tmp_path, ext):
    p = tmp_path / f"t{ext}"; dataio.make_template(p)
    rows = dataio.read_table(p)
    assert rows[0]["nik"] == "3578010101900001"                         # nol/angka 16 digit tidak rusak
    hrd = S(be, "hrd")
    res = be.import_preview(hrd, p)
    # contoh template memakai rekening BCA 10 digit: lolos di BCA, ditolak di Mandiri
    assert (res[0][1] is not None) == (R.BANK == "BCA")

def test_import_validation_errors(be, tmp_path):
    hrd = S(be, "hrd")
    p = tmp_path / "bad.csv"
    write_csv(p, [row(nik="123"), row(jabatan="Ngarang"), row(gaji_pokok="-5"), row(id="999"), row(periode="2026-13")])
    res = be.import_preview(hrd, p)
    assert all(r[1] is None and r[2] for r in res) and len(res) == 5
    with pytest.raises(ValueError): be.import_commit(hrd, res)          # semua-atau-tidak-sama-sekali
    assert be.pending() == 0

def test_import_commit_stages_then_encrypts(be, tmp_path):
    hrd = S(be, "hrd"); p = tmp_path / "ok.csv"
    write_csv(p, [row(nama="Import Satu", nik="3578010101900011"), row(nama="Import Dua", nik="3578010101900012")], ",")
    res = be.import_preview(hrd, p); assert all(r[1] for r in res)      # pemisah koma juga terbaca
    assert be.import_commit(hrd, res) == 2 and be.pending() == 4
    assert b"3578010101900011" not in (be.dir / "gaji_rsa.db").read_bytes()
    be.encrypt_all(hrd)

def test_update_existing_by_id_keeps_profile(be, tmp_path):
    hrd = S(be, "hrd"); p = tmp_path / "upd.csv"
    write_csv(p, [row(id="1", nama="", departemen="", jabatan="", tgl_mulai="", status="", nik="", no_rekening="",
                      nama_rekening="", gaji_pokok="6000000", periode=PER)])
    res = be.import_preview(hrd, p); assert res[0][1] is not None, res[0][2]
    be.import_commit(hrd, res)
    assert 1 not in be.st_prof and (1, PER) in be.st_pay                # hanya gaji yang diantrekan
    be.logout(hrd)

def test_bad_files(be, tmp_path):
    hrd = S(be, "hrd")
    p = tmp_path / "x.csv"; p.write_text("a;b\n1;2\n", encoding="utf-8")
    with pytest.raises(ValueError): be.import_preview(hrd, p)           # kolom tidak lengkap
    q = tmp_path / "x.pdf"; q.write_text("x")
    with pytest.raises(ValueError): be.import_preview(hrd, q)           # format salah

def test_csv_injection_neutralised():
    assert dataio.safe("=cmd|' /C calc'!A0").startswith("'") and dataio.safe("+1+1").startswith("'")
    assert dataio.safe("Budi") == "Budi" and dataio.safe(123) == 123

@pytest.mark.parametrize("ext", [".csv", ".xlsx"])
def test_exports(be, tmp_path, ext):
    b = S(be, "bendahara"); be.publish(b, PER, DEMO_VAULT_PW) if any(r[2] == "DRAFT" for r in be.pay_rows(b, PER)) else None
    rek, tr = tmp_path / f"rekap{ext}", tmp_path / f"tr{ext}"
    assert be.export_rekap(b, rek, PER, DEMO_VAULT_PW) >= 5
    n = be.export_transfer(b, tr, PER, DEMO_VAULT_PW); assert n >= 5
    if ext == ".csv":
        txt = tr.read_text(encoding="utf-8-sig"); assert "GAJI " + PER in txt and R.BANK in txt
    for u in ("hrd", "pimpinan", "karyawan", "admin"):
        with pytest.raises(PermissionError): be.export_rekap(S(be, u), rek, PER, DEMO_VAULT_PW)
