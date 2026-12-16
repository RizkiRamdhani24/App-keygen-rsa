from pathlib import Path
from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateEdit, QFileDialog,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QSizeGrip,
                               QStackedWidget, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)
import dataio, rules as R, slip as slipmod
from backend import MENU, ROLE_NAMES, Backend, rupiah
from inti.kunci import PasswordSalah
from .theme import font
from .widgets import Backdrop, Card, GlitchOverlay, PasswordEdit, ValButton, WinBtn, reveal

GLITCH_MS = 150
TITLES = {"home": "Beranda", "data": "Data Karyawan", "gaji": "Input Gaji", "impor": "Import Data",
          "enkripsi": "Enkripsi", "dekripsi": "Dekripsi", "terbit": "Terbit & Ekspor",
          "audit": "Audit Log", "akun": "Akun & Backup", "slip": "Slip Saya"}
DEMO = [("Admin IT", "admin", "admin123"), ("HRD", "hrd", "hrd123"), ("Bendahara", "bendahara", "bendahara123"),
        ("Pimpinan", "pimpinan", "pimpinan123"), ("Karyawan", "karyawan", "karyawan123")]
OK, BAD, DIM = "#3DDC97", "#FF4655", "#768079"


# ------------------------------------------------------------------ helpers
def heading(t):
    l = QLabel(t.upper()); l.setFont(font(42, kind="tall", spacing=2)); return l


def note(t="", color=DIM):
    l = QLabel(t); l.setFont(font(12, bold=False, spacing=0.3)); l.setWordWrap(True)
    l.setStyleSheet(f"color:{color};"); return l


def flash(label, text, ok=False):
    label.setText(text); label.setStyleSheet(f"color:{OK if ok else BAD};")


def lbl(t):
    l = QLabel(t.upper()); l.setFont(font(10, spacing=1.5)); l.setStyleSheet(f"color:{DIM};"); return l


def ptitle(t):
    l = QLabel(t.upper()); l.setFont(font(13, spacing=1.5)); l.setStyleSheet(f"color:{BAD};"); return l


def table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels([h.upper() for h in headers])
    t.verticalHeader().hide(); t.setShowGrid(False); t.setAlternatingRowColors(True)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.horizontalHeader().setStretchLastSection(True); t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    return t


def fill(t, rows, headers=None, narrow_id=False, fit=False):
    if headers:
        t.setColumnCount(len(headers)); t.setHorizontalHeaderLabels([h.upper() for h in headers])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    if narrow_id:
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
    t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            t.setItem(r, c, QTableWidgetItem(str(v)))
    if fit:                                   # kolom mengikuti isi, kolom terakhir mengisi sisa
        h = t.horizontalHeader()
        for c in range(t.columnCount() - 1):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(t.columnCount() - 1, QHeaderView.Stretch)


def ro(text=""):
    e = QLineEdit(text); e.setReadOnly(True); return e


def combo(items=()):
    c = QComboBox(); c.addItems(list(items)); return c


class Panel(QWidget):
    """Kotak bawah halaman (gaya form paper)."""
    def __init__(self):
        super().__init__(); self.setObjectName("panel"); self.setAttribute(Qt.WA_StyledBackground)
        self.g = QGridLayout(self); self.g.setContentsMargins(26, 14, 26, 14)
        self.g.setHorizontalSpacing(18); self.g.setVerticalSpacing(3)

    def put(self, row, col, text, widget, span=1):
        self.g.addWidget(lbl(text), row, col, 1, span); self.g.addWidget(widget, row + 1, col, 1, span)


def page_layout(page):
    lay = QVBoxLayout(page); lay.setContentsMargins(40, 20, 40, 20); lay.setSpacing(4); return lay


def head(lay, h, sb, tbl=None):
    lay.addWidget(h); lay.addWidget(sb); lay.addSpacing(4)
    if tbl is not None:
        lay.addWidget(tbl, 1)


def ask_save(parent, name, filters="Excel (*.xlsx);;CSV (*.csv)"):
    path, sel = QFileDialog.getSaveFileName(parent, "Simpan file", str(Path.home() / name), filters)
    if path and not Path(path).suffix:
        path += ".xlsx" if "xlsx" in sel else (".pdf" if "pdf" in sel else ".csv")
    return path


class Page(QWidget):
    def __init__(self, be, sess):
        super().__init__(); self.be, self.sess = be, sess
    def refresh(self): pass
    def items(self): return []


# ------------------------------------------------------------------ pages
class HomePage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Beranda"); self.sb = note(f"{sess.nama} · {sess.role_name}")
        self.cards = [Card("-") for _ in range(4)]
        row = QHBoxLayout()
        for c in self.cards: row.addWidget(c)
        head(lay, self.h, self.sb); lay.addSpacing(16); lay.addLayout(row); lay.addStretch()

    def refresh(self):
        for c, (t, v) in zip(self.cards, self.be.stats(self.sess)):
            c.title = t.upper(); c.set_value(str(v))

    def items(self): return [self.h, self.sb] + self.cards


class DataPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Data karyawan"); self.sb = note("NIK, NPWP, dan nomor rekening disimpan terenkripsi.")
        self.tbl = table(["ID", "Nama", "Departemen", "Jabatan", "Mulai", "Status", "Data pribadi"])
        self.tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        head(lay, self.h, self.sb, self.tbl); self.rows, self.panel = [], None
        if sess.role in ("hrd", "bendahara"):
            self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
            self.who, self.nama = QComboBox(), QLineEdit()
            self.dept, self.jab, self.stat = combo(R.DEPARTEMEN), combo(R.JABATAN), combo(R.STATUS)
            self.tgl = QDateEdit(); self.tgl.setCalendarPopup(True); self.tgl.setDisplayFormat("dd/MM/yyyy")
            self.nik, self.npwp, self.rek, self.nrek = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
            self.nik.setMaxLength(16); self.npwp.setMaxLength(20); self.rek.setMaxLength(20)
            self.btn = ValButton("Simpan"); self.btn.setFixedWidth(220); self.btn.clicked.connect(self.save)
            self.msg = note("")
            g.addWidget(ptitle("Input karyawan"), 0, 0, 1, 4)
            for c, (t, w) in enumerate([("Karyawan", self.who), ("Nama", self.nama), ("Departemen", self.dept), ("Jabatan", self.jab)]):
                p.put(1, c, t, w)
            for c, (t, w) in enumerate([("Tanggal mulai", self.tgl), ("Status", self.stat), ("NIK (16 digit)", self.nik), ("NPWP (opsional)", self.npwp)]):
                p.put(3, c, t, w)
            p.put(5, 0, f"No. rekening {R.BANK}", self.rek); p.put(5, 1, "Nama pemilik rekening", self.nrek)
            g.addWidget(self.btn, 6, 3); g.addWidget(self.msg, 7, 0, 1, 4)
            for c in range(4): g.setColumnStretch(c, 1)
            self.who.currentIndexChanged.connect(self.pick)

    def refresh(self):
        self.rows = self.be.employees(self.sess)
        st = {"ENC": "TERENKRIPSI", "MENUNGGU": "MENUNGGU", "NONE": "BELUM ADA"}
        fill(self.tbl, [(i, n, d, j, QDate.fromString(t, "yyyy-MM-dd").toString("dd/MM/yyyy"), s, st[x])
                        for i, n, d, j, t, s, x in self.rows])
        if self.panel:
            self.who.blockSignals(True); self.who.clear(); self.who.addItem("+ Karyawan baru", None)
            for r in self.rows: self.who.addItem(f"{r[0]} — {r[1]}", r[0])
            self.who.blockSignals(False); self.pick()

    def pick(self):
        r = next((x for x in self.rows if x[0] == self.who.currentData()), None)
        self.nama.setText(r[1] if r else "")
        for cb, v in ((self.dept, r[2] if r else None), (self.jab, r[3] if r else None), (self.stat, r[5] if r else None)):
            cb.setCurrentIndex(max(0, cb.findText(v)) if v else 0)
        self.tgl.setDate(QDate.fromString(r[4], "yyyy-MM-dd") if r else QDate.currentDate())
        for e in (self.nik, self.npwp, self.rek, self.nrek):
            e.clear(); e.setPlaceholderText("isi semua data pribadi jika diubah" if r else "")

    def save(self):
        f = dict(nama=self.nama.text(), dept=self.dept.currentText(), jabatan=self.jab.currentText(),
                 tgl=self.tgl.date().toString("yyyy-MM-dd"), status=self.stat.currentText(), nik=self.nik.text(),
                 npwp=self.npwp.text(), no_rek=self.rek.text(), nama_rek=self.nrek.text())
        try:
            eid = self.be.stage_employee(self.sess, self.who.currentData(), f)
        except (ValueError, PermissionError) as e:
            return flash(self.msg, str(e))
        self.refresh(); flash(self.msg, f"Tersimpan (ID {eid}). Data pribadi menunggu di menu Enkripsi.", True)

    def items(self): return [self.h, self.sb, self.tbl] + ([self.panel] if self.panel else [])


class GajiPage(Page):
    FIELDS = [("gaji_pokok", "Gaji pokok"), ("lembur", "Lembur"), ("tunj_jabatan", "Tunjangan jabatan"),
              ("uang_makan", "Uang makan"), ("tunj_lain", "Tunjangan lain"), ("pot_absen", "Potongan absen"),
              ("pot_terlambat", "Potongan terlambat"), ("pph21", "PPh21")]

    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Input gaji"); self.sb = note("Gaji menunggu di memori sampai tombol Enkripsi ditekan.")
        self.tbl = table(["ID", "Nama", "Status gaji", "Tanggal terbit"])
        self.tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        head(lay, self.h, self.sb, self.tbl)
        self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
        self.who, self.per = QComboBox(), combo(R.periode_options())
        self.ed = {k: QLineEdit() for k, _ in self.FIELDS}
        self.bpjs = QCheckBox("Hitung BPJS otomatis (1% + 2% + 1%)"); self.bpjs.setChecked(True)
        self.btn = ValButton("Simpan"); self.btn.setFixedWidth(220); self.btn.clicked.connect(self.save)
        self.msg = note("")
        g.addWidget(ptitle("Gaji per periode"), 0, 0, 1, 4)
        cells = [("Karyawan", self.who), ("Periode", self.per)] + [(t, self.ed[k]) for k, t in self.FIELDS]
        for i, (t, w) in enumerate(cells[:10]):
            p.put(1 + (i // 4) * 2, i % 4, t, w)
        g.addWidget(self.bpjs, 6, 2); g.addWidget(self.btn, 6, 3); g.addWidget(self.msg, 7, 0, 1, 4)
        for c in range(4): g.setColumnStretch(c, 1)
        self.per.currentIndexChanged.connect(self.reload)

    def reload(self):
        fill(self.tbl, self.be.pay_rows(self.sess, self.per.currentText()))

    def refresh(self):
        self.who.clear()
        for r in self.be.employees(self.sess): self.who.addItem(f"{r[0]} — {r[1]}", r[0])
        self.reload()

    def save(self):
        try:
            _, _, net = self.be.stage_pay(self.sess, self.who.currentData(), self.per.currentText(),
                                          {k: e.text() for k, e in self.ed.items()}, self.bpjs.isChecked())
        except (ValueError, PermissionError) as e:
            return flash(self.msg, str(e))
        for e in self.ed.values(): e.clear()
        self.reload(); flash(self.msg, f"Tersimpan. Gaji bersih {rupiah(net)}. Lanjut ke menu Enkripsi.", True)

    def items(self): return [self.h, self.sb, self.tbl, self.panel]


class ImportPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self); self.results = []
        self.h = heading("Import data")
        self.sb = note("Format kolom NIK dan nomor rekening sebagai Teks di Excel agar angka tidak berubah. "
                       "Baris yang salah ditampilkan sebelum apa pun disimpan.")
        self.tbl = table(["Baris", "Nama", "Departemen", "Jabatan", "Periode", "Gaji pokok", "Hasil"])
        self.tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        head(lay, self.h, self.sb, self.tbl)
        self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
        self.file = ro("Belum ada file")
        b1, b2 = ValButton("Template CSV", primary=False), ValButton("Template XLSX", primary=False)
        self.bpick = ValButton("Pilih file…"); self.bgo = ValButton("Masukkan ke antrean")
        for b in (b1, b2, self.bpick, self.bgo): b.setFixedWidth(220)
        self.bgo.setEnabled(False); self.msg = note("")
        b1.clicked.connect(lambda: self.template(".csv")); b2.clicked.connect(lambda: self.template(".xlsx"))
        self.bpick.clicked.connect(self.choose); self.bgo.clicked.connect(self.commit)
        g.addWidget(ptitle("File CSV atau XLSX"), 0, 0, 1, 4)
        p.put(1, 0, "File terpilih", self.file, 2)
        g.addWidget(b1, 2, 2); g.addWidget(b2, 2, 3); g.addWidget(self.bpick, 4, 2); g.addWidget(self.bgo, 4, 3)
        g.addWidget(self.msg, 5, 0, 1, 4); g.setColumnStretch(0, 1); g.setColumnStretch(1, 1)

    def template(self, ext):
        path = ask_save(self, f"template_karyawan{ext}", "Excel (*.xlsx)" if ext == ".xlsx" else "CSV (*.csv)")
        if path:
            dataio.make_template(path); flash(self.msg, "Template tersimpan. Hapus baris contoh sebelum diisi.", True)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Pilih file", str(Path.home()), "Data (*.csv *.xlsx)")
        if path: self.load(path)

    def load(self, path):
        try:
            self.results = self.be.import_preview(self.sess, path)
        except (ValueError, PermissionError, OSError) as e:
            self.results = []; self.bgo.setEnabled(False)
            return flash(self.msg, str(e) if isinstance(e, (ValueError, PermissionError)) else "FILE TIDAK BISA DIBACA")
        self.file.setText(Path(path).name); rows = []
        for line, c, err, raw in self.results:
            if c:
                pay = c["pay"]; rows.append((line, c["f"]["nama"], c["f"]["dept"], c["f"]["jabatan"],
                                             pay[0] if pay else "-", rupiah(pay[1]["gaji_pokok"]) if pay else "-", "OK"))
            else:
                rows.append((line, raw.get("nama", ""), raw.get("departemen", ""), raw.get("jabatan", ""),
                             raw.get("periode", "") or "-", "-", err))
        fill(self.tbl, rows, fit=True)
        for r, (_, c, err, _) in enumerate(self.results):
            if not c:
                it = self.tbl.item(r, 6); it.setForeground(QColor(BAD)); it.setToolTip(err)
        bad = sum(1 for r in self.results if r[1] is None)
        self.bgo.setEnabled(bool(self.results) and bad == 0)
        flash(self.msg, f"{len(self.results)} baris dibaca, {bad} salah." + ("" if bad else " Siap dimasukkan ke antrean."), bad == 0)

    def commit(self):
        try:
            n = self.be.import_commit(self.sess, self.results)
        except (ValueError, PermissionError) as e:
            return flash(self.msg, str(e))
        self.results = []; self.bgo.setEnabled(False); self.file.setText("Belum ada file")
        flash(self.msg, f"{n} baris masuk antrean. Lanjut ke menu Enkripsi.", True)

    def refresh(self):
        self.tbl.setRowCount(0); self.results = []; self.bgo.setEnabled(False); self.msg.setText("")
        self.file.setText("Belum ada file")

    def items(self): return [self.h, self.sb, self.tbl, self.panel]


class EncryptPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Enkripsi"); self.sb = note("Hasil enkripsi seluruh data. Hanya butuh kunci publik.")
        self.tbl = table(["ID", "Nama", "Jenis", "Periode", "Status", "Blok", "Ciphertext"])
        self.tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        head(lay, self.h, self.sb, self.tbl)
        self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
        bits, e, fp = be.key_info(); self.per = combo(R.periode_options())
        self.btn = ValButton("Enkripsi semua"); self.btn.setFixedWidth(240); self.btn.clicked.connect(self.run)
        self.msg = note("")
        g.addWidget(ptitle("Kunci publik"), 0, 0, 1, 4)
        for c, (t, v) in enumerate([("Algoritma", "RSA-OAEP (SHA-256)"), ("Ukuran kunci", f"{bits} bit"), ("Eksponen (e)", str(e))]):
            p.put(1, c, t, ro(v))
        p.put(1, 3, "Periode gaji", self.per)
        p.put(3, 0, "Sidik jari kunci publik (SHA-256)", ro(fp), 3)
        g.addWidget(self.btn, 4, 3); g.addWidget(self.msg, 5, 0, 1, 4)
        for c in range(3): g.setColumnStretch(c, 1)
        self.per.currentIndexChanged.connect(self.reload)

    def reload(self):
        fill(self.tbl, [(i, n, j, per, st, nn, ct[:22] + "…" if ct != "-" else "-")
                        for i, n, j, per, st, nn, ct, _ in self.be.cipher_rows(self.sess, self.per.currentText())])
        self.btn.setText(f"ENKRIPSI SEMUA ({self.be.pending()})"); self.btn.update()

    def refresh(self): self.reload()

    def run(self):
        try:
            n = self.be.encrypt_all(self.sess)
        except (ValueError, PermissionError) as e:
            return flash(self.msg, str(e))
        self.reload(); flash(self.msg, f"{n} data berhasil dienkripsi.", True)

    def items(self): return [self.h, self.sb, self.tbl, self.panel]


class DecryptPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Dekripsi"); self.sb = note("")
        self.tbl = table(["ID"]); head(lay, self.h, self.sb, self.tbl)
        self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
        self.pw, self.st, self.per = PasswordEdit(), ro("Terkunci"), combo(R.periode_options())
        self.btn = ValButton("Dekripsi semua"); self.btn.setFixedWidth(240); self.btn.clicked.connect(self.run)
        self.msg = note("")
        g.addWidget(ptitle("Kunci privat · vault"), 0, 0, 1, 4)
        p.put(1, 0, "Password vault", self.pw); p.put(1, 1, "Status vault", self.st); p.put(1, 2, "Periode gaji", self.per)
        g.addWidget(self.btn, 2, 3); g.addWidget(self.msg, 3, 0, 1, 4)
        for c in range(3): g.setColumnStretch(c, 1)
        self.per.currentIndexChanged.connect(self.cipher_view)

    def cipher_view(self):
        fill(self.tbl, [(i, n, j, per, st, nn, ct[:24] + "…" if ct != "-" else "-")
                        for i, n, j, per, st, nn, ct, _ in self.be.cipher_rows(self.sess, self.per.currentText())],
             ["ID", "Nama", "Jenis", "Periode", "Status", "Blok", "Ciphertext"], narrow_id=True)
        self.sb.setText("Data masih berupa ciphertext. Masukkan password vault untuk mendekripsi.")

    def refresh(self):                       # plaintext tidak boleh tertinggal di layar
        self.pw.reset(); self.msg.setText(""); self.st.setText("Terkunci"); self.cipher_view()

    def run(self):
        try:
            rows = self.be.decrypt_all(self.sess, self.pw.text(), self.per.currentText())
        except PasswordSalah:
            return flash(self.msg, "PASSWORD VAULT SALAH")
        except (ValueError, PermissionError) as e:
            return flash(self.msg, str(e))
        self.pw.reset(); out = []
        for r in rows:
            pf, sl = r["prof"], r["slip"]
            if pf is False or sl is False:
                out.append((r["id"], r["nama"], r["dept"], "RUSAK", "RUSAK", "-", "-", "-", "-")); continue
            a, b, n = R.totals(sl) if sl else (0, 0, 0)
            out.append((r["id"], r["nama"], r["dept"], R.mask_nik(pf["nik"]) if pf else "-",
                        f"{pf['bank']} {R.mask_rek(pf['no_rek'])}" if pf else "-",
                        rupiah(a) if sl else "-", rupiah(b) if sl else "-", rupiah(n) if sl else "-",
                        {"terbit": "TERBIT", "draft": "DRAFT"}.get(r["status"], "-")))
        fill(self.tbl, out, ["ID", "Nama", "Departemen", "NIK", "Rekening", "Pendapatan", "Potongan", "Bersih", "Slip"], fit=True)
        self.sb.setText("Hasil dekripsi. Data ini hilang dari layar saat pindah halaman.")
        self.st.setText("Terkunci (otomatis)"); flash(self.msg, "Berhasil. Vault dikunci kembali.", True)

    def items(self): return [self.h, self.sb, self.tbl, self.panel]


class TerbitPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Terbit & ekspor")
        self.sb = note("Slip yang diterbitkan ditandatangani digital (RSA-PSS). Karyawan hanya melihat slip yang sudah terbit.")
        self.tbl = table(["ID", "Nama", "Status slip", "Tanggal terbit"])
        self.tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        head(lay, self.h, self.sb, self.tbl)
        self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
        self.per, self.pw = combo(R.periode_options()), PasswordEdit()
        self.btns = [ValButton("Terbitkan slip"), ValButton("Ekspor rekap", primary=False),
                     ValButton("Ekspor transfer " + R.BANK, primary=False)]
        row = QHBoxLayout()
        for b in self.btns: b.setFixedWidth(230); row.addWidget(b)
        row.addStretch()
        self.btns[0].clicked.connect(self.publish); self.btns[1].clicked.connect(self.rekap); self.btns[2].clicked.connect(self.transfer)
        self.msg = note("")
        g.addWidget(ptitle("Periode dan password vault"), 0, 0, 1, 4)
        p.put(1, 0, "Periode gaji", self.per); p.put(1, 1, "Password vault", self.pw)
        g.addLayout(row, 3, 0, 1, 4); g.addWidget(self.msg, 4, 0, 1, 4)
        for c in range(4): g.setColumnStretch(c, 1)
        self.per.currentIndexChanged.connect(self.reload)

    def reload(self): fill(self.tbl, self.be.pay_rows(self.sess, self.per.currentText()))
    def refresh(self): self.pw.reset(); self.msg.setText(""); self.reload()

    def _do(self, fn, *a, ok):
        try:
            n = fn(*a)
        except PasswordSalah:
            return flash(self.msg, "PASSWORD VAULT SALAH")
        except (ValueError, PermissionError, OSError) as e:
            return flash(self.msg, str(e) if isinstance(e, (ValueError, PermissionError)) else "GAGAL MENULIS FILE")
        self.pw.reset(); self.reload(); flash(self.msg, ok.format(n=n), True)

    def publish(self):
        self._do(self.be.publish, self.sess, self.per.currentText(), self.pw.text(), ok="{n} slip diterbitkan dan ditandatangani.")

    def rekap(self):
        per = self.per.currentText(); path = ask_save(self, f"rekap_gaji_{per.replace('/', '-')}.xlsx")
        if path:
            self._do(self.be.export_rekap, self.sess, path, per, self.pw.text(),
                     ok="{n} baris diekspor. PERHATIAN: file ini TIDAK terenkripsi, hapus setelah dipakai.")

    def transfer(self):
        per = self.per.currentText(); path = ask_save(self, f"transfer_{R.BANK}_{per.replace('/', '-')}.csv", "CSV (*.csv);;Excel (*.xlsx)")
        if path:
            self._do(self.be.export_transfer, self.sess, path, per, self.pw.text(),
                     ok="{n} transfer diekspor. PERHATIAN: berisi nomor rekening tanpa enkripsi, hapus setelah diunggah ke bank.")

    def items(self): return [self.h, self.sb, self.tbl, self.panel]


class AuditPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Audit log"); self.sb = note("Setiap catatan terikat hash catatan sebelumnya, jadi perubahan atau penghapusan akan terdeteksi.")
        self.tbl = table(["Waktu", "User", "Aksi", "Detail"])
        self.btn = ValButton("Verifikasi rantai", glitch=False); self.bx = ValButton("Ekspor CSV", primary=False)
        self.res = note(""); self.btn.clicked.connect(self.check); self.bx.clicked.connect(self.export)
        top = QHBoxLayout(); top.addWidget(self.btn); top.addWidget(self.bx); top.addWidget(self.res, 1)
        head(lay, self.h, self.sb); lay.addLayout(top); lay.addSpacing(6); lay.addWidget(self.tbl, 1)

    def refresh(self):
        fill(self.tbl, [(t[:19].replace("T", " "), u, a, d) for t, u, a, d in self.be.audit_rows(self.sess)])

    def check(self):
        ok, bad = self.be.catatan.periksa_rantai()
        flash(self.res, "Rantai utuh." if ok else f"Rantai rusak di baris #{bad}.", ok)

    def export(self):
        path = ask_save(self, "audit_log.csv", "CSV (*.csv);;Excel (*.xlsx)")
        if path:
            n = self.be.export_audit(self.sess, path); flash(self.res, f"{n} baris diekspor.", True); self.refresh()

    def items(self): return [self.h, self.sb, self.btn, self.bx, self.tbl]


class AccountPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self)
        self.h = heading("Akun & backup"); self.sb = note("Admin tidak memegang private key dan tidak bisa membaca data gaji.")
        self.tbl = table(["Username", "Role", "Nama", "ID karyawan"]); head(lay, self.h, self.sb, self.tbl)
        self.panel = p = Panel(); g = p.g; lay.addSpacing(6); lay.addWidget(p)
        self.btn = ValButton("Backup sekarang"); self.btn.setFixedWidth(240); self.btn.clicked.connect(self.backup)
        self.msg = note("Menyalin database (tetap terenkripsi). Simpan salinan private key di tempat terpisah.")
        g.addWidget(ptitle("Backup database"), 0, 0, 1, 2); g.addWidget(self.msg, 1, 0); g.addWidget(self.btn, 1, 1)
        g.setColumnStretch(0, 1)

    def refresh(self):
        fill(self.tbl, [(u, ROLE_NAMES[r], n, e) for u, r, n, e in self.be.users(self.sess)])

    def backup(self): flash(self.msg, "Tersimpan: " + self.be.backup(self.sess).name, True)
    def items(self): return [self.h, self.sb, self.tbl, self.panel]


class SlipPage(Page):
    def __init__(self, be, sess):
        super().__init__(be, sess); lay = page_layout(self); self.cur = None
        self.h = heading("Slip saya"); self.sb = note(f"{sess.nama}. Hanya slip yang sudah diterbitkan yang tampil.")
        self.per = combo(); self.per.setFixedWidth(200); self.btn = ValButton("Unduh PDF"); self.btn.setFixedWidth(220)
        self.btn.clicked.connect(self.pdf); self.msg = note("")
        self.view = QTextBrowser(); self.view.document().setDefaultFont(QFont("Poppins"))
        top = QHBoxLayout(); top.addWidget(lbl("Periode")); top.addWidget(self.per); top.addStretch()
        top.addWidget(self.msg, 1); top.addWidget(self.btn)
        head(lay, self.h, self.sb); lay.addLayout(top); lay.addSpacing(6); lay.addWidget(self.view, 1)
        self.per.currentIndexChanged.connect(self.show_slip)

    def refresh(self):
        self.per.blockSignals(True); self.per.clear(); self.per.addItems(self.be.slip_periods(self.sess))
        self.per.blockSignals(False); self.msg.setText(""); self.show_slip()

    def show_slip(self):
        if not self.per.count():
            self.cur = None; self.btn.setEnabled(False)
            return self.view.setHtml("<body style='background-color:#161C22;color:#768079;font-family:Poppins;'><p>Belum ada slip yang diterbitkan.</p></body>")
        try:
            self.cur = self.be.read_slip(self.sess, self.sess.emp_id, self.per.currentText())
        except (LookupError, ValueError, PermissionError) as e:
            self.cur = None; return flash(self.msg, str(e))
        self.btn.setEnabled(True); self.view.setHtml(slipmod.slip_html(self.cur, dark=True))

    def pdf(self):
        if not self.cur: return
        path = ask_save(self, f"Slip_{self.cur['kode']}_{self.cur['periode'].replace('/', '-')}.pdf", "PDF (*.pdf)")
        if path:
            slipmod.slip_pdf(self.cur, path); flash(self.msg, "PDF tersimpan.", True)

    def items(self): return [self.h, self.sb, self.view]


PAGES = {"home": HomePage, "data": DataPage, "gaji": GajiPage, "impor": ImportPage, "enkripsi": EncryptPage,
         "dekripsi": DecryptPage, "terbit": TerbitPage, "audit": AuditPage, "akun": AccountPage, "slip": SlipPage}


# ------------------------------------------------------------------ login
class LoginPage(QWidget):
    def __init__(self, be, on_ok):
        super().__init__(); self.be, self.on_ok = be, on_ok
        root = QHBoxLayout(self); root.setContentsMargins(90, 0, 60, 0)
        left = QVBoxLayout(); left.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.title = QLabel('SISTEM<span style="color:#FF4655">GAJI</span>')
        self.title.setFont(font(56, kind="wide", spacing=0)); self.title.setTextFormat(Qt.RichText)
        self.lu, self.lp = lbl("Username"), lbl("Password")
        self.user, self.pw = QLineEdit(), PasswordEdit()
        for e in (self.user, self.pw): e.setFixedWidth(380); e.returnPressed.connect(self.submit)
        self.btn = ValButton("Masuk"); self.btn.setFixedWidth(380); self.btn.clicked.connect(self.submit)
        self.msg = note("", BAD)
        left.addWidget(self.title); left.addSpacing(28)
        for w in (self.lu, self.user, self.lp, self.pw): left.addWidget(w)
        left.addSpacing(18); left.addWidget(self.btn); left.addSpacing(8); left.addWidget(self.msg)
        right = QVBoxLayout(); right.setAlignment(Qt.AlignVCenter | Qt.AlignRight); right.setSpacing(8)
        self.dt = ptitle("Akun demo (klik untuk mengisi)"); right.addWidget(self.dt)
        self.demo = []
        for label, u, p in DEMO:
            b = ValButton(label, primary=False); b.setFixedSize(240, 38)
            b.clicked.connect(lambda _=False, u=u, p=p: (self.user.setText(u), self.pw.setText(p)))
            right.addWidget(b); self.demo.append(b)
        self.vh = note("Password vault demo: Vault#2026"); right.addWidget(self.vh)
        root.addLayout(left, 3); root.addLayout(right, 1)

    def prepare(self):
        self.user.clear(); self.pw.reset(); self.msg.setText(""); self.user.setFocus()
        reveal([self.title, self.lu, self.user, self.lp, self.pw, self.btn, self.dt] + self.demo, step=40, delay=40)

    def submit(self):
        s = self.be.login(self.user.text(), self.pw.text())
        if s is None:
            return self.msg.setText("Username atau password salah.")
        self.on_ok(s)


# ------------------------------------------------------------------ shell
class Dashboard(QWidget):
    def __init__(self, be, sess, win):
        super().__init__(); self.win, self.hist = win, []
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        side = QWidget(); side.setFixedWidth(270)
        sl = QVBoxLayout(side); sl.setContentsMargins(24, 18, 10, 22); sl.setSpacing(8)
        self.brand = ptitle("Menu"); sl.addWidget(self.brand)
        self.stack, self.pages, self.nav = QStackedWidget(), {}, {}
        for k in MENU[sess.role]:
            self.pages[k] = PAGES[k](be, sess); self.stack.addWidget(self.pages[k])
            b = ValButton(TITLES[k], primary=False, glitch=True); b.setFont(font(12, spacing=1.2))
            b.setFixedSize(230, 42); b.clicked.connect(lambda _=False, k=k: self.go(k)); self.nav[k] = b; sl.addWidget(b)
        sl.addStretch()
        out = ValButton("Logout", primary=False); out.setFixedSize(230, 42)
        out.clicked.connect(win.confirm.ask); sl.addWidget(out); self.out = out
        lay.addWidget(side); lay.addWidget(self.stack, 1)

    def go(self, key, push=True):
        if push and (not self.hist or self.hist[-1] != key): self.hist.append(key)
        for k, b in self.nav.items(): b.setPrimary(k == key)
        page = self.pages[key]; self.stack.setCurrentWidget(page); page.refresh()
        reveal(page.items(), delay=GLITCH_MS); self.win.topbar.set_back(len(self.hist) > 1)

    def back(self):
        if len(self.hist) > 1:
            self.hist.pop(); self.go(self.hist[-1], push=False)

    def enter(self):
        self.go("home"); reveal([self.brand] + list(self.nav.values()) + [self.out], step=40, delay=GLITCH_MS)


class TopBar(QWidget):
    def __init__(self, win):
        super().__init__(); self.win = win; self.setFixedHeight(44)
        lay = QHBoxLayout(self); lay.setContentsMargins(20, 0, 0, 0); lay.setSpacing(0)
        t = QLabel('SISTEM<span style="color:#FF4655">GAJI</span>'); t.setFont(font(13, kind="wide", spacing=0.5)); lay.addWidget(t)
        self.back = QPushButton("←  KEMBALI"); self.back.setObjectName("back"); self.back.setFont(font(12, spacing=1.5))
        self.back.setCursor(Qt.PointingHandCursor); self.back.clicked.connect(win.go_back); self.back.hide()
        lay.addSpacing(20); lay.addWidget(self.back); lay.addStretch()
        self.who = note(""); lay.addWidget(self.who); lay.addSpacing(14)
        self.bmin, self.bmax, self.bx = WinBtn("min"), WinBtn("max"), WinBtn("close")
        self.bmin.clicked.connect(win.showMinimized); self.bmax.clicked.connect(win.toggle_max); self.bx.clicked.connect(win.close)
        for b in (self.bmin, self.bmax, self.bx): lay.addWidget(b)

    def set_back(self, v): self.back.setVisible(v)
    def set_user(self, t): self.who.setText(t)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.win.windowHandle():
            self.win.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e): self.win.toggle_max()


class Confirm(QWidget):
    def __init__(self, win, on_yes):
        super().__init__(win); self.win = win; self.hide()
        outer = QVBoxLayout(self); outer.setAlignment(Qt.AlignCenter)
        box = QWidget(); box.setObjectName("cbox"); box.setFixedSize(480, 200)
        box.setStyleSheet("#cbox{background:#1F2326;border-left:4px solid #FF4655;}")
        bl = QVBoxLayout(box); bl.setContentsMargins(30, 22, 30, 22)
        t = QLabel("KELUAR?"); t.setFont(font(34, kind="tall", spacing=2))
        bl.addWidget(t); bl.addWidget(note("Sesi diakhiri dan vault dikunci. Data yang belum dienkripsi akan hilang.")); bl.addStretch()
        row = QHBoxLayout(); no = ValButton("Batal", primary=False); no.clicked.connect(self.hide)
        yes = ValButton("Logout", glitch=True); yes.clicked.connect(lambda: (self.hide(), on_yes()))
        row.addWidget(no); row.addWidget(yes); bl.addLayout(row); outer.addWidget(box)

    def ask(self):
        self.setGeometry(self.win.rect()); self.show(); self.raise_()

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(8, 12, 18, 215))


class MainWindow(Backdrop):
    def __init__(self, be: Backend):
        super().__init__(); self.be, self.sess, self.dash = be, None, None
        self.setWindowFlag(Qt.FramelessWindowHint); self.resize(1280, 780)
        self.setMinimumSize(1100, 700); self.setWindowTitle("SistemGaji")
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        self.topbar = TopBar(self); lay.addWidget(self.topbar)
        self.stack = QStackedWidget(); lay.addWidget(self.stack, 1)
        self.login = LoginPage(be, self.on_login); self.stack.addWidget(self.login)
        self.confirm = Confirm(self, self.logout); self.glitch = GlitchOverlay(self)
        self.grip = QSizeGrip(self); self.grip.setFixedSize(16, 16)
        QApplication.instance().aboutToQuit.connect(be.brankas.kunci)
        QTimer.singleShot(0, self.show_login)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.glitch.setGeometry(self.rect()); self.confirm.setGeometry(self.rect())
        self.grip.move(self.width() - 16, self.height() - 16); self.grip.raise_()
        self.topbar.bmax.maximized = self.isMaximized(); self.topbar.bmax.update()

    def toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def show_login(self):
        self.stack.setCurrentWidget(self.login); self.login.prepare()
        self.topbar.set_user(""); self.topbar.set_back(False); self.glitch.start()

    def on_login(self, sess):
        self.glitch.start()
        self.sess = sess; self.dash = Dashboard(self.be, sess, self)
        self.stack.addWidget(self.dash); self.stack.setCurrentWidget(self.dash)
        self.topbar.set_user(f"{sess.nama} · {sess.role_name}"); self.dash.enter()

    def logout(self):
        self.be.logout(self.sess)
        self.stack.removeWidget(self.dash); self.dash.deleteLater(); self.dash = None
        self.show_login()

    def go_back(self):
        if self.dash: self.dash.back()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.confirm.hide() if self.confirm.isVisible() else self.go_back()
