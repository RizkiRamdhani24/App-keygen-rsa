"""Enkripsi data hanya dengan RSA-OAEP (SHA-256), dipecah per blok.

Isi tiap blok sebelum dienkripsi:
  [32 byte sidik][2 byte nomor blok][2 byte jumlah blok][potongan data]
Sidik = SHA-256(ID record + seluruh data), agar blok tidak bisa ditukar atau dibuang.
"""
import hashlib, struct
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding


class DataRusak(Exception):
    def __init__(self):
        super().__init__("Data rusak atau kunci salah")


def _oaep():
    return padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _sidik(id_record: str, data: bytes) -> bytes:
    return hashlib.sha256(id_record.encode() + b"\0" + data).digest()


def enkripsi(publik, id_record: str, data: bytes) -> bytes:
    ukuran = publik.key_size // 8 - 66 - 36          # sisa ruang untuk data per blok
    potongan = [data[i:i + ukuran] for i in range(0, len(data), ukuran)] or [b""]
    sidik = _sidik(id_record, data)
    return b"".join(publik.encrypt(sidik + struct.pack(">HH", i, len(potongan)) + p, _oaep())
                    for i, p in enumerate(potongan))


def dekripsi(privat, id_record: str, sandi: bytes) -> bytes:
    n = privat.key_size // 8
    if not sandi or len(sandi) % n:
        raise DataRusak()
    jumlah, data, sidik = len(sandi) // n, b"", None
    try:
        for i in range(jumlah):
            blok = privat.decrypt(sandi[i * n:(i + 1) * n], _oaep())
            sidik = sidik or blok[:32]
            if blok[:32] != sidik or struct.unpack(">HH", blok[32:36]) != (i, jumlah):
                raise DataRusak()
            data += blok[36:]
    except (ValueError, struct.error):
        raise DataRusak() from None
    if _sidik(id_record, data) != sidik:
        raise DataRusak()
    return data
