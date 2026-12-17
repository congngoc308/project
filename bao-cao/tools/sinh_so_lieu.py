"""Sinh các bảng / hình số liệu cho báo cáo quản lý dự án (tiến độ, chi phí, EVM).

Mọi con số tiến độ, chi phí, EVM trong báo cáo đều tính từ các giả định ở đầu file này.
Sửa giả định rồi chạy lại:  python tools/sinh_so_lieu.py   (từ thư mục bao-cao)
Kết quả ghi vào bao-cao/sinh/*.tex, main.tex \\input các file đó.
"""

from __future__ import annotations

import datetime as dt
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "sinh"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- giả định chung
START = dt.date(2026, 9, 7)          # thứ Hai tuần 1
STATUS_DAY = 74                      # ngày làm việc thứ 74 = thứ Năm 17/12/2026 (ngày đo EVM)
HOLIDAYS: set[dt.date] = set()       # lịch tính theo tuần 5 ngày; nghỉ lễ đã nằm trong dự phòng

PEOPLE = {  # mã: (họ tên, vai trò, đơn giá đ/giờ)
    "C": ("Nguyễn Thành Công", "Quản lý dự án, phát triển backend", 80_000),
    "V": ("Vương Đình Hiếu", "Thiết kế và phát triển giao diện", 70_000),
    "T": ("Trần Trung Hiếu", "Phân tích nghiệp vụ, kiểm thử", 70_000),
}

# mã, WBS, tên, tiền nhiệm, (lạc quan, khả dĩ, bi quan) ngày, {người: giờ/ngày}
ACTS = [
    ("A", "1.1.1", "Khởi tạo dự án, lập Project Charter", [], (3, 5, 7), {"C": 2, "V": 1, "T": 2}),
    ("B", "1.2.1", "Khảo sát nghiệp vụ bếp bia hơi", ["A"], (7, 10, 13), {"C": 1, "V": 1, "T": 3}),
    ("C", "1.2.2", "Đặc tả yêu cầu và tiêu chí nghiệm thu", ["B"], (4, 5, 6), {"C": 2, "T": 3}),
    ("D", "1.1.2", "Lập kế hoạch quản lý dự án", ["A"], (7, 10, 13), {"C": 2, "T": 1}),
    ("E", "1.3.1", "Phân tích, thiết kế hệ thống", ["C"], (8, 10, 12), {"C": 3, "T": 2}),
    ("F", "1.3.2", "Thiết kế giao diện, prototype", ["C"], (6, 8, 10), {"V": 4}),
    ("G", "1.4.1", "CSDL và sổ kho chỉ ghi thêm", ["E"], (4, 5, 6), {"C": 4}),
    ("H", "1.4.2", "Backend vận hành", ["G"], (8, 10, 12), {"C": 4, "T": 1}),
    ("I", "1.4.3", "Backend kiểm soát, báo cáo AvT", ["H"], (7, 10, 13), {"C": 4, "T": 1}),
    ("J", "1.4.4", "Giao diện vận hành (máy tính bảng)", ["F", "G"], (10, 12, 14), {"V": 4}),
    ("K", "1.4.5", "Giao diện quản lý", ["I", "J"], (8, 10, 12), {"C": 1, "V": 4}),
    ("L", "1.4.6", "Dữ liệu mẫu 30 ngày, đồng hồ demo", ["I"], (4, 5, 6), {"C": 2, "T": 2}),
    ("M", "1.5.1", "Kiểm thử theo AC, sửa lỗi", ["K", "L"], (6, 8, 10), {"C": 2, "V": 2, "T": 4}),
    ("N", "1.6.1", "Đóng gói Docker, tài liệu hướng dẫn", ["M"], (2, 3, 4), {"C": 3, "T": 1}),
    ("O", "1.6.2", "Nghiệm thu, trình diễn", ["N"], (1, 2, 3), {"C": 3, "V": 3, "T": 3}),
    ("P", "1.7.1", "Báo cáo tổng kết, đóng dự án", ["O", "D"], (6, 8, 10), {"C": 3, "V": 2, "T": 3}),
]

# Chi phí trực tiếp ngoài nhân công: (mã hoạt động, nội dung, số tiền)
DIRECT = [
    ("B", "Hai buổi khảo sát tại quán bia hơi (đi lại, gọi món)", 600_000),
    ("M", "Mượn máy tính bảng thử giao diện (bồi dưỡng)", 200_000),
    ("P", "In, đóng quyển báo cáo", 300_000),
]
CONTINGENCY = 0.10   # dự phòng rủi ro, nằm trong đường cơ sở
MANAGEMENT = 0.05    # dự phòng quản lý, ngoài đường cơ sở

# Thực tế đến ngày đo (ngày làm việc): bắt đầu, kết thúc (None = đang làm), % hoàn thành, hệ số chi phí thực/kế hoạch
ACTUAL = {
    "A": (0, 5, 100, 1.00),
    "B": (5, 13, 100, 0.90),
    "D": (5, 18, 100, 1.15),
    "C": (13, 17, 100, 1.00),
    "E": (17, 25, 100, 0.95),
    "F": (17, 24, 100, 0.90),
    "G": (25, 28, 100, 0.85),
    "H": (28, 36, 100, 0.95),
    "I": (36, 44, 100, 1.00),
    "J": (28, 44, 100, 1.30),   # gánh CR-01..CR-03 (giao diện theo vai trò, "Đã bưng", PIN 5 số)
    "K": (44, 52, 100, 1.10),
    "L": (44, 47, 100, 1.00),
    "M": (52, 62, 100, 1.25),
    "N": (62, 65, 100, 1.00),
    "O": (65, 67, 100, 1.00),
    "P": (67, None, 50, 1.10),  # đang viết báo cáo; CR-04 đổi bối cảnh bia hơi tính vào đây
}


# ---------------------------------------------------------------- tiện ích
def day_to_date(d: int) -> dt.date:
    """Ngày làm việc thứ d (0 = sáng thứ Hai tuần 1) -> ngày lịch."""
    w, r = divmod(d, 5)
    return START + dt.timedelta(weeks=w, days=r)


def fmt_date(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def money(x: float) -> str:
    s = f"{round(x):,}".replace(",", ".")
    return s


def mil(x: float, nd: int = 2) -> str:
    return f"{x / 1e6:.{nd}f}".replace(".", "{,}")


def num(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}".replace(".", "{,}")


def w(name: str, text: str) -> None:
    (OUT / name).write_text(text, encoding="utf-8")
    print("ghi", name)


# ---------------------------------------------------------------- tiến độ (CPM, PERT)
acts = {a[0]: dict(id=a[0], wbs=a[1], name=a[2], pred=a[3], omp=a[4], res=a[5]) for a in ACTS}
order = [a[0] for a in ACTS]
for a in acts.values():
    o, m, p = a["omp"]
    a["te"] = (o + 4 * m + p) / 6
    a["sd"] = (p - o) / 6
    a["dur"] = round(a["te"])
    a["hpd"] = sum(a["res"].values())
    a["hours"] = a["dur"] * a["hpd"]
    a["labor"] = sum(a["dur"] * h * PEOPLE[p_][2] for p_, h in a["res"].items())

# lượt đi
done: set[str] = set()
while len(done) < len(acts):
    for k in order:
        a = acts[k]
        if k in done or any(p not in done for p in a["pred"]):
            continue
        a["es"] = max([acts[p]["ef"] for p in a["pred"]], default=0)
        a["ef"] = a["es"] + a["dur"]
        done.add(k)
T = max(a["ef"] for a in acts.values())
succ = {k: [x for x in order if k in acts[x]["pred"]] for k in order}
for k in reversed(order):
    pass
done = set()
while len(done) < len(acts):
    for k in reversed(order):
        a = acts[k]
        if k in done or any(s not in done for s in succ[k]):
            continue
        a["lf"] = min([acts[s]["ls"] for s in succ[k]], default=T)
        a["ls"] = a["lf"] - a["dur"]
        a["tf"] = a["ls"] - a["es"]
        a["ff"] = min([acts[s]["es"] for s in succ[k]], default=T) - a["ef"]
        done.add(k)
crit = [k for k in order if acts[k]["tf"] == 0]
crit_path = []
cur = [k for k in crit if not acts[k]["pred"]][0]
while True:
    crit_path.append(cur)
    nxt = [s for s in succ[cur] if acts[s]["tf"] == 0 and acts[s]["es"] == acts[cur]["ef"]]
    if not nxt:
        break
    cur = nxt[0]
var_cp = sum(acts[k]["sd"] ** 2 for k in crit_path)
sd_cp = math.sqrt(var_cp)
te_cp = sum(acts[k]["te"] for k in crit_path)


def phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


deadline_days = 89  # 15/01/2027 (thứ Sáu tuần 18) là hết ngày làm việc thứ 90 -> mốc 90
deadline_days = 90
p_deadline = phi((deadline_days - te_cp) / sd_cp)

# bảng hoạt động
rows = []
for k in order:
    a = acts[k]
    o, m, p = a["omp"]
    rows.append(f"{k} & {a['wbs']} & {a['name']} & {', '.join(a['pred']) or '--'} & {o} & {m} & {p} & {num(a['te'],1)} & {a['dur']} \\\\")
w("bang_hoat_dong.tex", "\n".join(rows) + "\n")

rows = []
for k in order:
    a = acts[k]
    c = "\\textbf{%s}" % k if a["tf"] == 0 else k
    rows.append(f"{c} & {a['dur']} & {a['es']} & {a['ef']} & {a['ls']} & {a['lf']} & {a['tf']} & {a['ff']} & "
                f"{fmt_date(day_to_date(a['es']))} & {fmt_date(day_to_date(a['ef'] - 1))} & {'Có' if a['tf'] == 0 else ''} \\\\")
w("bang_cpm.tex", "\n".join(rows) + "\n")

w("so_lieu_tien_do.tex", "\n".join([
    f"\\newcommand\\TongNgay{{{T}}}",
    f"\\newcommand\\DuongGang{{{'--'.join(crit_path)}}}",
    f"\\newcommand\\NgayBatDau{{{fmt_date(START)}}}",
    f"\\newcommand\\NgayKetThucKH{{{fmt_date(day_to_date(T - 1))}}}",
    f"\\newcommand\\TeDuongGang{{{num(te_cp,1)}}}",
    f"\\newcommand\\SdDuongGang{{{num(sd_cp,2)}}}",
    f"\\newcommand\\XacSuatHan{{{num(100*p_deadline,1)}}}",
    f"\\newcommand\\HanNgay{{{deadline_days}}}",
    f"\\newcommand\\SoHoatDong{{{len(order)}}}",
]) + "\n")

# sơ đồ mạng AON (TikZ)
level: dict[str, int] = {}
for k in order:
    level[k] = max([level[p] + 1 for p in acts[k]["pred"]], default=0)
rowpos = {"A": 0, "B": 0, "D": 1.55, "C": 0, "E": 0, "F": -1.55, "G": 0, "H": 0, "I": 0, "J": -1.55, "K": 0,
          "L": 1.55, "M": 0, "N": 0, "O": 0, "P": 0}
lines = []
for k in order:
    a = acts[k]
    style = "nodecrit" if a["tf"] == 0 else "nodeact"
    x = level[k] * 2.05
    y = rowpos[k]
    lines.append(
        f"\\node[{style}] ({k}) at ({x:.2f},{y:.2f}) {{\\aon{{{a['es']}}}{{{a['dur']}}}{{{a['ef']}}}{{{k}}}{{{a['ls']}}}{{{a['tf']}}}{{{a['lf']}}}}};")
for k in order:
    for p in acts[k]["pred"]:
        st = "edgecrit" if acts[k]["tf"] == 0 and acts[p]["tf"] == 0 and acts[p]["ef"] == acts[k]["es"] else "edgeact"
        if (p, k) == ("D", "P"):  # vòng phía trên để không cắt qua các nút khác
            lines.append(f"\\draw[{st}] ({p}.north) -- ++(0,0.55) -| ({k}.north);")
        else:
            lines.append(f"\\draw[{st}] ({p}) -- ({k});")
w("so_do_mang.tex", "\n".join(lines) + "\n")

# Gantt (pgfgantt, mỗi ô = 1 ngày làm việc)
weeks = math.ceil(max(T, deadline_days) / 5)
g = []
g.append("\\gantttitle{Tuần}{%d}\\\\" % (weeks * 5))
g.append("".join("\\gantttitle{%d}{5}" % (i + 1) for i in range(weeks)) + "\\\\")
groups = [("1.1 Quản lý dự án", ["A", "D"]), ("1.2 Yêu cầu", ["B", "C"]), ("1.3 Thiết kế", ["E", "F"]),
          ("1.4 Xây dựng", ["G", "H", "I", "J", "K", "L"]), ("1.5 Kiểm thử", ["M"]),
          ("1.6 Bàn giao", ["N", "O"]), ("1.7 Kết thúc", ["P"])]
for gname, ks in groups:
    s = min(acts[k]["es"] for k in ks) + 1
    e = max(acts[k]["ef"] for k in ks)
    g.append(f"\\ganttgroup{{{gname}}}{{{s}}}{{{e}}}\\\\")
    for k in ks:
        a = acts[k]
        st = "[bar/.append style={fill=crit}]" if a["tf"] == 0 else ""
        g.append(f"\\ganttbar{st}{{{k}. {a['name']}}}{{{a['es'] + 1}}}{{{a['ef']}}}\\\\")
g.append(f"\\ganttmilestone{{Nghiệm thu nội bộ}}{{{acts['O']['ef']}}}\\\\")
g.append(f"\\ganttmilestone{{Nộp báo cáo (hạn 17/01/2027)}}{{{deadline_days}}}")
w("gantt.tex", "\n".join(g) + "\n")
w("gantt_so_o.tex", f"\\newcommand\\GanttSoO{{{weeks*5}}}\n")

# ---------------------------------------------------------------- chi phí
direct_by = {}
for k, _, v in DIRECT:
    direct_by[k] = direct_by.get(k, 0) + v
labor_total = sum(a["labor"] for a in acts.values())
direct_total = sum(v for _, _, v in DIRECT)
estimate = labor_total + direct_total
cont = estimate * CONTINGENCY
baseline = estimate + cont
mgmt = baseline * MANAGEMENT
budget = baseline + mgmt
hours_total = sum(a["hours"] for a in acts.values())

rows = []
for k in order:
    a = acts[k]
    res = ", ".join(f"{p}:{h}" for p, h in a["res"].items())
    dc = direct_by.get(k, 0)
    rows.append(f"{k} & {a['wbs']} & {a['name']} & {res} & {a['hours']} & {money(a['labor'])} & "
                f"{money(dc) if dc else '--'} & {money(a['labor'] + dc)} \\\\")
w("bang_chi_phi.tex", "\n".join(rows) + "\n")

rows = []
for p_, (name, role, rate) in PEOPLE.items():
    h = sum(a["dur"] * a["res"].get(p_, 0) for a in acts.values())
    rows.append(f"{p_} & {name} & {role} & {money(rate)} & {h} & {money(h * rate)} \\\\")
w("bang_nhan_luc.tex", "\n".join(rows) + "\n")

rows = [f"{k} & {t} & {money(v)} \\\\" for k, t, v in DIRECT]
w("bang_chi_phi_truc_tiep.tex", "\n".join(rows) + "\n")

w("so_lieu_chi_phi.tex", "\n".join([
    f"\\newcommand\\ChiPhiNhanCong{{{money(labor_total)}}}",
    f"\\newcommand\\ChiPhiTrucTiep{{{money(direct_total)}}}",
    f"\\newcommand\\UocLuong{{{money(estimate)}}}",
    f"\\newcommand\\DuPhongRuiRo{{{money(cont)}}}",
    f"\\newcommand\\DuongCoSo{{{money(baseline)}}}",
    f"\\newcommand\\DuPhongQuanLy{{{money(mgmt)}}}",
    f"\\newcommand\\NganSach{{{money(budget)}}}",
    f"\\newcommand\\TongGio{{{hours_total}}}",
    f"\\newcommand\\TyLeDuPhong{{{round(CONTINGENCY*100)}}}",
    f"\\newcommand\\TyLeQuanLy{{{round(MANAGEMENT*100)}}}",
    f"\\newcommand\\NganSachSo{{{budget/1e6:.3f}}}",
    f"\\newcommand\\DuongCoSoSo{{{baseline/1e6:.3f}}}",
]) + "\n")

# macro theo từng hoạt động cho WBS Dictionary: \TGA (ngày), \GioA (giờ công), \CPA (chi phí), \NgayA (từ - đến)
w("so_lieu_hoat_dong.tex", "\n".join(
    f"\\newcommand\\TG{k}{{{acts[k]['dur']}}}\\newcommand\\Gio{k}{{{acts[k]['hours']}}}"
    f"\\newcommand\\CPHD{k}{{{money(acts[k]['labor'] + direct_by.get(k, 0))}}}"
    f"\\newcommand\\Ngay{k}{{{fmt_date(day_to_date(acts[k]['es']))} -- {fmt_date(day_to_date(acts[k]['ef'] - 1))}}}"
    for k in order) + "\n")

# ngân sách theo nhóm WBS
rows = []
for gname, ks in groups:
    lab = sum(acts[k]["labor"] for k in ks)
    dc = sum(direct_by.get(k, 0) for k in ks)
    rows.append(f"{gname} & {money(lab)} & {money(dc) if dc else '--'} & {money(lab + dc)} & {num(100*(lab+dc)/estimate,1)}\\% \\\\")
w("bang_ngan_sach_wbs.tex", "\n".join(rows) + "\n")


# đường cơ sở chi phí: phân bổ đều theo ngày trong mỗi hoạt động; dự phòng rủi ro rải theo tỷ lệ
def planned_cost_until(day: float) -> float:
    s = 0.0
    for k in order:
        a = acts[k]
        tot = a["labor"] + direct_by.get(k, 0)
        frac = min(max((day - a["es"]) / a["dur"], 0), 1)
        s += tot * frac
    return s


def pv(day: float) -> float:
    return planned_cost_until(day)  # BAC = estimate (không gồm dự phòng)


def ev(day: float) -> float:
    s = 0.0
    for k in order:
        a = acts[k]
        st, fi, pct, _ = ACTUAL[k]
        tot = a["labor"] + direct_by.get(k, 0)
        if fi is not None:
            frac = min(max((day - st) / (fi - st), 0), 1)
        else:
            frac = min(max((day - st) / (STATUS_DAY - st), 0), 1) * pct / 100 if day > st else 0
        s += tot * frac
    return s


def ac(day: float) -> float:
    s = 0.0
    for k in order:
        a = acts[k]
        st, fi, pct, f = ACTUAL[k]
        tot = a["labor"] + direct_by.get(k, 0)
        if fi is not None:
            frac = min(max((day - st) / (fi - st), 0), 1)
        else:
            frac = min(max((day - st) / (STATUS_DAY - st), 0), 1) * pct / 100 if day > st else 0
        s += tot * frac * f
    return s


cum = []
for wk in range(1, weeks + 1):
    d = wk * 5
    cum.append((wk, planned_cost_until(d)))
def dat(name: str, pts) -> None:
    w(name, "x y\n" + "\n".join(f"{x:.2f} {y:.3f}" for x, y in pts) + "\n")


dat("duong_co_so.dat", [(0, 0)] + [(wk, v / 1e6) for wk, v in cum])
dat("duong_co_so_dp.dat", [(0, 0)] + [(wk, v * (1 + CONTINGENCY) / 1e6) for wk, v in cum])
rows = []
for wk, v in cum:
    rows.append((wk, v))
tbl = []
for i in range(0, len(rows), 1):
    wk, v = rows[i]
    prev = rows[i - 1][1] if i else 0
    tbl.append(f"{wk} & {fmt_date(day_to_date((wk-1)*5))} & {money(v - prev)} & {money(v)} & {money(v*(1+CONTINGENCY))} \\\\")
w("bang_duong_co_so.tex", "\n".join(tbl) + "\n")

# ---------------------------------------------------------------- EVM
BAC = estimate
ev_pts, ac_pts, pv_pts = [], [], []
checkpoints = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, STATUS_DAY]
for d in checkpoints:
    pv_pts.append((d / 5, pv(d)))
    ev_pts.append((d / 5, ev(d)))
    ac_pts.append((d / 5, ac(d)))
dat("evm_pv.dat", [(d / 5, pv(d) / 1e6) for d in range(0, T + 1, 5)] + [(T / 5, pv(T) / 1e6)])
dat("evm_ev.dat", [(0, 0)] + [(x, v / 1e6) for x, v in ev_pts])
dat("evm_ac.dat", [(0, 0)] + [(x, v / 1e6) for x, v in ac_pts])

rows = []
for d in [20, 40, 60, STATUS_DAY]:
    P, E, A = pv(d), ev(d), ac(d)
    rows.append(f"{fmt_date(day_to_date(d - 1))} (ngày {d}) & {mil(P)} & {mil(E)} & {mil(A)} & {mil(E-P)} & {mil(E-A)} & {num(E/P)} & {num(E/A)} \\\\")
w("bang_evm_ky.tex", "\n".join(rows) + "\n")

P, E, A = pv(STATUS_DAY), ev(STATUS_DAY), ac(STATUS_DAY)
SPI, CPI = E / P, E / A
EAC1 = BAC / CPI
EAC2 = A + (BAC - E)
EAC3 = A + (BAC - E) / (CPI * SPI)
ETC = EAC1 - A
VAC = BAC - EAC1
TCPI = (BAC - E) / (BAC - A)
TCPI_base = (BAC - E) / (baseline - A)
w("so_lieu_evm.tex", "\n".join([
    f"\\newcommand\\NgayDo{{{fmt_date(day_to_date(STATUS_DAY - 1))}}}",
    f"\\newcommand\\NgayDoSo{{{STATUS_DAY}}}",
    f"\\newcommand\\BAC{{{mil(BAC)}}}",
    f"\\newcommand\\PV{{{mil(P)}}}",
    f"\\newcommand\\EV{{{mil(E)}}}",
    f"\\newcommand\\AC{{{mil(A)}}}",
    f"\\newcommand\\SV{{{mil(E-P)}}}",
    f"\\newcommand\\CV{{{mil(E-A)}}}",
    f"\\newcommand\\SPI{{{num(SPI)}}}",
    f"\\newcommand\\CPI{{{num(CPI)}}}",
    f"\\newcommand\\EACa{{{mil(EAC1)}}}",
    f"\\newcommand\\EACb{{{mil(EAC2)}}}",
    f"\\newcommand\\EACc{{{mil(EAC3)}}}",
    f"\\newcommand\\ETC{{{mil(ETC)}}}",
    f"\\newcommand\\VAC{{{mil(VAC)}}}",
    f"\\newcommand\\TCPI{{{num(TCPI)}}}",
    f"\\newcommand\\TCPIb{{{num(TCPI_base)}}}",
    f"\\newcommand\\PhanTramXong{{{num(100*E/BAC,1)}}}",
    f"\\newcommand\\PhanTramKH{{{num(100*P/BAC,1)}}}",
    f"\\newcommand\\DuongCoSoTr{{{mil(baseline)}}}",
    f"\\newcommand\\EVMx{{{STATUS_DAY/5:.1f}}}",
]) + "\n")

# tiến độ thực tế từng hoạt động tại ngày đo
rows = []
for k in order:
    a = acts[k]
    st, fi, pct, f = ACTUAL[k]
    tot = a["labor"] + direct_by.get(k, 0)
    pvk = tot * min(max((STATUS_DAY - a["es"]) / a["dur"], 0), 1)
    evk = tot * pct / 100
    ack = evk * f
    rows.append(f"{k} & {a['name']} & {fmt_date(day_to_date(st))} & {fmt_date(day_to_date(fi-1)) if fi else 'đang làm'} & "
                f"{pct}\\% & {mil(pvk)} & {mil(evk)} & {mil(ack)} \\\\")
w("bang_evm_hd.tex", "\n".join(rows) + "\n")

# phân bổ nguồn lực theo tuần (giờ/tuần mỗi người)
rows = []
for wk in range(1, weeks + 1):
    cells = []
    for p_ in PEOPLE:
        h = 0
        for d in range((wk - 1) * 5, wk * 5):
            for a in acts.values():
                if a["es"] <= d < a["ef"]:
                    h += a["res"].get(p_, 0)
        cells.append(h)
    rows.append((wk, cells))
w("bang_tai_nguon_luc.tex", "\n".join(
    f"{wk} & " + " & ".join(str(c) for c in cells) + f" & {sum(cells)} \\\\" for wk, cells in rows) + "\n")
w("bieu_do_nguon_luc.tex", "\n".join(
    "\\addplot+[ybar, bar width=4pt] coordinates {" + " ".join(f"({wk},{cells[i]})" for wk, cells in rows) + "};"
    for i in range(len(PEOPLE))) + "\n")
print("T =", T, "đường găng", crit_path, "dự toán", money(estimate), "BAC", money(BAC),
      "SPI", round(SPI, 3), "CPI", round(CPI, 3), "P(hạn)", round(p_deadline, 3))
