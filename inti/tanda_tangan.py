"""Tanda tangan digital RSA-PSS (SHA-256)."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding


def _pss():
    return padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH)


def tanda_tangani(privat, data: bytes) -> bytes:
    return privat.sign(data, _pss(), hashes.SHA256())


def verifikasi(publik, data: bytes, tanda: bytes) -> bool:
    try:
        publik.verify(tanda, data, _pss(), hashes.SHA256())
        return True
    except InvalidSignature:
        return False
