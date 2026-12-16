"""Hash password login dengan Argon2id."""
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

_ph = PasswordHasher()  # default argon2-cffi = Argon2id


def buat_hash(pw: str) -> str:
    return _ph.hash(pw)


def cocok(hashed: str, pw: str) -> bool:
    try:
        return _ph.verify(hashed, pw)
    except (VerifyMismatchError, InvalidHashError):
        return False


def perlu_hash_ulang(hashed: str) -> bool:
    return _ph.check_needs_rehash(hashed)
