"""Pasangan kunci RSA. Kunci privat disimpan terkunci password."""
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric import rsa

FILE_PRIVAT, FILE_PUBLIK = "private.key", "public.pem"


class PasswordSalah(Exception):
    pass


def kunci_ada(folder) -> bool:
    return all((Path(folder) / f).exists() for f in (FILE_PRIVAT, FILE_PUBLIK))


def buat_kunci(password: str, folder, bit: int = 3072) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if any((folder / f).exists() for f in (FILE_PRIVAT, FILE_PUBLIK)):
        raise FileExistsError("File kunci sudah ada; tidak ditimpa")
    if len(password) < 8:
        raise ValueError("Password minimal 8 karakter")
    privat = rsa.generate_private_key(public_exponent=65537, key_size=bit)
    (folder / FILE_PRIVAT).write_bytes(privat.private_bytes(
        s.Encoding.PEM, s.PrivateFormat.PKCS8, s.BestAvailableEncryption(password.encode())))
    (folder / FILE_PUBLIK).write_bytes(privat.public_key().public_bytes(
        s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo))


def muat_publik(folder):
    return s.load_pem_public_key((Path(folder) / FILE_PUBLIK).read_bytes())


def muat_privat(folder, password: str):
    try:
        return s.load_pem_private_key((Path(folder) / FILE_PRIVAT).read_bytes(), password.encode())
    except (ValueError, TypeError):
        raise PasswordSalah("Password salah atau file kunci rusak") from None
