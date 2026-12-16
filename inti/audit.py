"""Audit log berantai hash (SHA-256). Ubah/hapus/sisip satu baris -> ketahuan.
Catatan: penyerang yang menguasai seluruh DB bisa menghitung ulang rantai,
jadi simpan/tandatangani hash terakhir (head) di tempat terpisah bila perlu."""
import hashlib, json, sqlite3
from datetime import datetime, timezone

HASH_AWAL = "0" * 64


def _hitung_hash(prev, ts, user, action, detail) -> str:
    # JSON kanonik -> tidak ambigu antar-field
    payload = json.dumps([prev, ts, user, action, detail], ensure_ascii=False,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


class CatatanAudit:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        conn.execute("""CREATE TABLE IF NOT EXISTS audit_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, user TEXT NOT NULL, action TEXT NOT NULL,
            detail TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL)""")
        conn.commit()

    def hash_terakhir(self) -> str:
        row = self.conn.execute(
            "SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        return row[0] if row else HASH_AWAL

    def catat(self, user: str, action: str, detail: str = "") -> str:
        """JANGAN masukkan plaintext gaji/password ke detail."""
        prev = self.hash_terakhir()
        ts = datetime.now(timezone.utc).isoformat()
        h = _hitung_hash(prev, ts, user, action, detail)
        self.conn.execute(
            "INSERT INTO audit_log(ts,user,action,detail,prev_hash,hash) "
            "VALUES(?,?,?,?,?,?)", (ts, user, action, detail, prev, h))
        self.conn.commit()
        return h

    def periksa_rantai(self) -> tuple[bool, int | None]:
        """Return (valid, id_baris_pertama_yang_rusak)."""
        prev = HASH_AWAL
        for id_, ts, u, a, d, ph, h in self.conn.execute(
                "SELECT id,ts,user,action,detail,prev_hash,hash "
                "FROM audit_log ORDER BY id"):
            if ph != prev or _hitung_hash(prev, ts, u, a, d) != h:
                return False, id_
            prev = h
        return True, None
