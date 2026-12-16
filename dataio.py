"""Baca/tulis CSV & XLSX untuk import dan export."""
import csv, io
from datetime import date, datetime
from pathlib import Path
import rules as R

HEADERS = ["id", "nama", "departemen", "jabatan", "tgl_mulai", "status", "nik", "npwp", "no_rekening",
           "nama_rekening", "periode", "gaji_pokok", "lembur", "tunj_jabatan", "uang_makan", "tunj_lain",
           "pot_absen", "pot_terlambat", "pph21"]
TEXT_COLS = ("nik", "npwp", "no_rekening", "nama_rekening", "id")
EXAMPLE = ["", "Contoh Nama", "Keuangan", "Staf", "2024-01-15", "Tetap", "3578010101900001", "",
           "5550100001", "Contoh Nama", R.periode_now(), "5600000", "0", "1800000", "260000", "0", "0", "0", "25000"]
MAX_BYTES, MAX_ROWS = 10_000_000, 5000


def safe(v):
    """Cegah CSV/Excel injection: sel yang diawali rumus dijadikan teks."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _s(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def read_table(path) -> list[dict]:
    p = Path(path)
    if p.stat().st_size > MAX_BYTES:
        raise ValueError("FILE TERLALU BESAR (MAKS 10 MB)")
    ext = p.suffix.lower()
    if ext == ".xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(p, read_only=True, data_only=True)
        rows = [list(r) for r in wb.active.iter_rows(values_only=True)]
        wb.close()
    elif ext in (".csv", ".txt"):
        text = p.read_text(encoding="utf-8-sig")
        try:
            dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
    else:
        raise ValueError("FORMAT FILE HARUS .CSV ATAU .XLSX")
    if not rows:
        raise ValueError("FILE KOSONG")
    head = [_s(h).lower() for h in rows[0]]
    miss = [h for h in HEADERS if h not in head]
    if miss:
        raise ValueError("KOLOM TIDAK LENGKAP: " + ", ".join(miss[:4]) + (" ..." if len(miss) > 4 else "") + " (GUNAKAN TEMPLATE)")
    out = []
    for r in rows[1:]:
        vals = [_s(c) for c in r]
        if not any(vals):
            continue
        out.append(dict(zip(head, vals + [""] * (len(head) - len(vals)))))
    if len(out) > MAX_ROWS:
        raise ValueError(f"MAKSIMAL {MAX_ROWS} BARIS PER FILE")
    return out


def write_table(path, headers, rows, text_cols=()):
    p = Path(path)
    if p.suffix.lower() == ".xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook(); ws = wb.active; ws.append(list(headers))
        for c in ws[1]:
            c.font = Font(bold=True)
        idx = {h: i for i, h in enumerate(headers)}
        for r in rows:
            ws.append([safe(str(v)) if headers[i] in text_cols else safe(v) for i, v in enumerate(r)])
        for h in text_cols:
            if h in idx:
                for cell in ws.iter_cols(min_col=idx[h] + 1, max_col=idx[h] + 1, min_row=2):
                    for c in cell:
                        c.number_format = "@"
        for i, h in enumerate(headers, 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = max(12, len(h) + 4)
        wb.save(p)
    else:
        with open(p, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")        # titik koma: cocok untuk Excel berbahasa Indonesia
            w.writerow(headers)
            for r in rows:
                w.writerow([safe(v) for v in r])


def make_template(path):
    write_table(path, HEADERS, [EXAMPLE], TEXT_COLS)
