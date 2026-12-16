"""Tampilan & PDF slip gaji (satu sumber HTML dipakai layar dan PDF)."""
from html import escape as esc
from PySide6.QtCore import QMarginsF
from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPdfWriter, QTextDocument
import rules as R

DARK = dict(bg="#161C22", fg="#ECE8E1", dim="#8A948F", acc="#FF4655", line="#2A3138", box="#1F2326")
LIGHT = dict(bg="#FFFFFF", fg="#14181C", dim="#5B6560", acc="#D6283A", line="#C9CED1", box="#F3F4F5")


def slip_html(d: dict, dark=True, full=False) -> str:
    c = DARK if dark else LIGHT
    a, b, net = R.totals(d)
    rek = d["no_rek"] if full else R.mask_rek(d["no_rek"])
    rows = lambda items: "".join(f"<tr><td>{esc(n)}</td><td align='right'>{R.num(v)}</td></tr>" for n, v in items)
    pairs = [("Nama", d["nama"]), ("Dept / Jabatan", f"{d['dept']} / {d['jabatan']}"),
             ("Kode", d["kode"]), ("Mulai bekerja", d["tgl_mulai"]),
             ("NIK", R.mask_nik(d["nik"])), ("Status / Periode", f"{d['status']} / {d['periode']}")]
    ident_html = "".join(
        f"<tr><td width='17%' style='color:{c['dim']}'>{pairs[i][0]}</td><td width='33%'>{esc(pairs[i][1])}</td>"
        f"<td width='20%' style='color:{c['dim']}'>{pairs[i+1][0]}</td><td width='30%' align='right'>{esc(pairs[i+1][1])}</td></tr>"
        for i in range(0, 6, 2))
    sig = ("TANDA TANGAN DIGITAL VALID" if d["valid"] else "TANDA TANGAN TIDAK VALID — JANGAN DIPERCAYA")
    sigc = c["fg"] if d["valid"] else c["acc"]
    return f"""<body style="background-color:{c['bg']};color:{c['fg']};font-family:Poppins;font-size:13px;">
<table width="100%" cellspacing="0" cellpadding="4"><tr>
 <td><span style="font-size:15px;font-weight:600;">{esc(R.COMPANY['nama'])}</span><br/>
 <span style="color:{c['dim']};font-size:11px;">{esc(' · '.join(R.COMPANY['alamat']))}</span></td>
 <td align="right"><span style="font-family:'Archivo Wide Black';font-size:30px;">SLIP GAJI</span></td></tr></table>
<table width="100%" cellspacing="0" cellpadding="0"><tr><td bgcolor="{c['acc']}" style="font-size:2px;">&nbsp;</td></tr></table>
<table width="100%" cellspacing="0" cellpadding="4">{ident_html}</table>
<table width="100%" cellspacing="0" cellpadding="0"><tr>
 <td width="48%" valign="top">
  <table width="100%" cellspacing="0" cellpadding="6"><tr><td bgcolor="{c['line']}"><b>PENDAPATAN</b></td><td bgcolor="{c['line']}"></td></tr></table>
  <table width="100%" cellspacing="0" cellpadding="3">{rows(d['pendapatan'])}</table>
  <table width="100%" cellspacing="0" cellpadding="6"><tr><td bgcolor="{c['line']}"><b>Total Pendapatan</b></td>
   <td bgcolor="{c['line']}" align="right"><b>{R.num(a)}</b></td></tr></table></td>
 <td width="4%"></td>
 <td width="48%" valign="top">
  <table width="100%" cellspacing="0" cellpadding="6"><tr><td bgcolor="{c['line']}"><b>POTONGAN</b></td><td bgcolor="{c['line']}"></td></tr></table>
  <table width="100%" cellspacing="0" cellpadding="3">{rows(d['potongan'])}</table>
  <table width="100%" cellspacing="0" cellpadding="6"><tr><td bgcolor="{c['line']}"><b>Total Potongan</b></td>
   <td bgcolor="{c['line']}" align="right"><b>{R.num(b)}</b></td></tr></table></td>
</tr></table>
<table width="100%" cellspacing="0" cellpadding="4"><tr>
 <td valign="bottom" style="color:{c['dim']};font-size:11px;">Gaji dibayarkan lewat transfer ke rekening karyawan<br/>
  {esc(d['bank'])} {esc(rek)} ({esc(d['nama_rek'])})</td>
 <td width="46%" align="right"><table width="100%" cellspacing="0" cellpadding="12" bgcolor="{c['box']}"><tr><td align="center">
  <span style="color:{c['dim']};font-size:12px;">Total Penerimaan Bulan Ini</span><br/>
  <span style="font-family:'Archivo Wide Black';font-size:30px;color:{c['acc']};">{R.num(net)}</span></td></tr></table></td>
</tr></table><br/>
<span style="color:{sigc};font-size:10px;">{sig} · diterbitkan {esc(d['tgl_terbit'] or '-')} · kode {d['sig'][:24]}</span>
</body>"""


def slip_pdf(d: dict, path):
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Poppins"))
    doc.setHtml(slip_html(d, dark=False, full=True))
    w = QPdfWriter(str(path))
    w.setPageSize(QPageSize(QPageSize.A4))
    w.setResolution(96)
    w.setPageMargins(QMarginsF(14, 14, 14, 14), QPageLayout.Millimeter)
    doc.print_(w)
