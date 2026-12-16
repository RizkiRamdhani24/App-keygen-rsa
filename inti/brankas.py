"""Brankas: satu pintu untuk semua operasi kunci."""
import json
from . import enkripsi, kunci, tanda_tangan


class BrankasTerkunci(PermissionError):
    pass


class Brankas:
    def __init__(self, folder):
        self.folder, self._privat = folder, None      # kunci privat hanya di memori

    def siapkan(self, password):
        kunci.buat_kunci(password, self.folder)

    def siap(self) -> bool:
        return kunci.kunci_ada(self.folder)

    def buka(self, password):
        self._privat = kunci.muat_privat(self.folder, password)

    def kunci(self):
        self._privat = None

    @property
    def terbuka(self) -> bool:
        return self._privat is not None

    def _ambil_privat(self):
        if self._privat is None:
            raise BrankasTerkunci("Brankas terkunci")
        return self._privat

    def enkripsi(self, id_record, data: dict) -> bytes:
        isi = json.dumps(data, ensure_ascii=False).encode()
        return enkripsi.enkripsi(kunci.muat_publik(self.folder), str(id_record), isi)

    def dekripsi(self, id_record, sandi: bytes) -> dict:
        return json.loads(enkripsi.dekripsi(self._ambil_privat(), str(id_record), sandi))

    def tanda_tangani(self, data: bytes) -> bytes:
        return tanda_tangan.tanda_tangani(self._ambil_privat(), data)

    def verifikasi(self, data: bytes, tanda: bytes) -> bool:
        return tanda_tangan.verifikasi(kunci.muat_publik(self.folder), data, tanda)
