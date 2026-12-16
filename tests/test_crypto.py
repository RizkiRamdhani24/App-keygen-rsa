import pytest
from inti.brankas import Brankas
from inti.enkripsi import DataRusak


def test_rsa(tmp_path):
    b = Brankas(tmp_path)
    b.siapkan("password123")
    data = {"nama": "Budi" * 300}
    sandi = b.enkripsi("pay:1", data)
    b.buka("password123")
    assert b.dekripsi("pay:1", sandi) == data
    for rusak in (sandi[:-384], sandi[384:] + sandi[:384], sandi[:-1] + bytes([sandi[-1] ^ 1])):
        with pytest.raises(DataRusak):
            b.dekripsi("pay:1", rusak)
    with pytest.raises(DataRusak):
        b.dekripsi("pay:2", sandi)
    assert b.verifikasi(b"slip", b.tanda_tangani(b"slip"))


def test_nominal():
    import rules as R
    assert R.to_amount("5,600,000.00") == R.to_amount("5600000.00") == 5600000
    with pytest.raises(ValueError):
        R.to_amount("339884.5")
