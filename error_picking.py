import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import requests
import io
import re
import html
import math
from datetime import datetime, timezone, timedelta

SHEET_ID_DEFAULT = "1pCLPIS2Gi55_hQPTAp8v753TeU6WWPbchAAKGPDg6wE"

MONTH_NAMES_ID = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
    5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
    9: "September", 10: "Oktober", 11: "November", 12: "Desember"
}

MONTH_SHORT_ID = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
    5: "Mei", 2 + 4: "Jun", 7: "Jul", 8: "Agu",
    9: "Sep", 10: "Okt", 11: "Nov", 12: "Des"
}

MONTH_LOOKUP_ID = {
    "januari": 1, "jan": 1, "februari": 2, "feb": 2, "maret": 3, "mar": 3,
    "april": 4, "apr": 4, "mei": 5, "may": 5, "juni": 6, "jun": 6,
    "juli": 7, "jul": 7, "agustus": 8, "agu": 8, "ags": 8,
    "september": 9, "sep": 9, "oktober": 10, "okt": 10,
    "november": 11, "nov": 11, "desember": 12, "des": 12
}

# =========================================================================
# AUTO-BYPASS FILTER CORONG GOOGLE SHEET VIA GID EXPORT
# =========================================================================
@st.cache_data(ttl=300, show_spinner=False)
def _discover_tab_gid(sheet_id, target_tab_name="ERROR PICKING"):
    """Mencari GID tab Google Sheet agar bisa mengunduh CSV utuh meski filter corong aktif."""
    target_low = str(target_tab_name).strip().lower()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for endpoint in ["htmlview", "edit"]:
        try:
            url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/{endpoint}"
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code != 200 or not resp.text:
                continue
            text = resp.text

            for m in re.finditer(r'name:\s*["\']([^"\']+)["\'][^}]{0,240}?gid:\s*["\'](\d+)["\']', text):
                nm = html.unescape(m.group(1)).strip().lower()
                if nm == target_low:
                    return m.group(2)

            for m in re.finditer(r'gid:\s*["\'](\d+)["\'][^}]{0,240}?name:\s*["\']([^"\']+)["\']', text):
                nm = html.unescape(m.group(2)).strip().lower()
                if nm == target_low:
                    return m.group(1)

            for m in re.finditer(r'id="sheet-button-(\d+)"[^>]*>\s*<a[^>]*>(.*?)</a>', text, flags=re.S):
                nm = re.sub(r'<[^>]+>', '', html.unescape(m.group(2))).strip().lower()
                if nm == target_low:
                    return m.group(1)
        except Exception:
            continue
    return None

@st.cache_data(ttl=90, show_spinner=False)
def _download_unfiltered_by_gid(sheet_id, gid):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    resp = requests.get(url, timeout=12)
    if resp.status_code != 200:
        return pd.DataFrame()
    head_s = resp.text[:300].lower()
    if "<!doctype html" in head_s or "<html" in head_s:
        return pd.DataFrame()
    df = pd.read_csv(io.StringIO(resp.text), dtype=str)
    df = df.dropna(how="all")
    df.columns = [str(c).strip() for c in df.columns]
    valid_cols = [c for c in df.columns if not (c.lower().startswith("unnamed:") and df[c].isna().all())]
    return df[valid_cols].reset_index(drop=True)

def ensure_unfiltered_picking_df(df_gviz, sheet_id=SHEET_ID_DEFAULT):
    """Jika hasil gviz terpotong akibat filter Google Sheet, otomatis ambil jalur export GID."""
    try:
        gid = _discover_tab_gid(sheet_id, "ERROR PICKING")
        if gid:
            df_full = _download_unfiltered_by_gid(sheet_id, gid)
            if not df_full.empty:
                has_expected = any(
                    any(k in c.lower() for k in ["picker", "timestamp", "error", "wavepick"])
                    for c in df_full.columns
                )
                if has_expected and len(df_full) > len(df_gviz):
                    return df_full
    except Exception:
        pass
    return df_gviz

# =========================================================================
# PARSER TANGGAL PER-BARIS PINTAR (CAMPURAN MM/DD/YYYY & DD/MM/YYYY)
# =========================================================================
_DT_REGEX = re.compile(
    r'^(\d{1,4})[/\-.](\d{1,2})[/\-.](\d{1,4})(?:\s+(\d{1,2})[:.](\d{1,2})(?:[:.](\d{1,2}))?)?'
)

def _safe_dt(yr, mo, dy, hh=0, mm=0, ss=0):
    try:
        return datetime(yr, mo, dy, hh, mm, ss)
    except ValueError:
        return pd.NaT

def parse_mixed_dates(series):
    vals = series.fillna("").astype(str).str.strip().tolist()
    n = len(vals)
    raw_tokens = [None] * n
    modes = [None] * n
    dmy_votes, mdy_votes = 0, 0

    for i, s in enumerate(vals):
        if not s or s.lower() in {"nan", "none", "-", "nat"}:
            continue
        m = _DT_REGEX.match(s)
        if not m:
            modes[i] = "OTHER"
            raw_tokens[i] = s
            continue

        p1, p2, p3 = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4)) if m.group(4) is not None else 0
        mm = int(m.group(5)) if m.group(5) is not None else 0
        ss = int(m.group(6)) if m.group(6) is not None else 0

        if p1 >= 1900:
            modes[i] = "YMD"
            raw_tokens[i] = (p1, p2, p3, hh, mm, ss)
        else:
            yr = p3 + 2000 if p3 < 100 else p3
            raw_tokens[i] = (p1, p2, yr, hh, mm, ss)
            if p1 > 12 and 1 <= p2 <= 12:
                modes[i] = "DMY"
                dmy_votes += 1
            elif p2 > 12 and 1 <= p1 <= 12:
                modes[i] = "MDY"
                mdy_votes += 1
            elif 1 <= p1 <= 12 and p1 == p2:
                modes[i] = "SAME"
            elif 1 <= p1 <= 12 and 1 <= p2 <= 12:
                modes[i] = "AMBIG"
            else:
                modes[i] = "OTHER"
                raw_tokens[i] = s

    global_default = "MDY" if mdy_votes > dmy_votes else "DMY"

    prev_hint = [None] * n
    last_m, last_idx = None, -1
    for i in range(n):
        if modes[i] in ("DMY", "MDY"):
            last_m, last_idx = modes[i], i
        prev_hint[i] = (last_m, i - last_idx if last_m else 999999)

    next_hint = [None] * n
    next_m, next_idx = None, -1
    for i in range(n - 1, -1, -1):
        if modes[i] in ("DMY", "MDY"):
            next_m, next_idx = modes[i], i
        next_hint[i] = (next_m, next_idx - i if next_m else 999999)

    parsed_out = []
    for i in range(n):
        md = modes[i]
        tok = raw_tokens[i]
        if md is None:
            parsed_out.append(pd.NaT)
        elif md == "YMD":
            yr, mo, dy, hh, mm, ss = tok
            parsed_out.append(_safe_dt(yr, mo, dy, hh, mm, ss))
        elif md in ("DMY", "SAME"):
            dy, mo, yr, hh, mm, ss = tok
            parsed_out.append(_safe_dt(yr, mo, dy, hh, mm, ss))
        elif md == "MDY":
            mo, dy, yr, hh, mm, ss = tok
            parsed_out.append(_safe_dt(yr, mo, dy, hh, mm, ss))
        elif md == "AMBIG":
            p_m, p_dist = prev_hint[i]
            n_m, n_dist = next_hint[i]
            if p_m and n_m:
                chosen = p_m if p_dist <= n_dist else n_m
            elif n_m:
                chosen = n_m
            elif p_m:
                chosen = p_m
            else:
                chosen = global_default

            a, b, yr, hh, mm, ss = tok
            dt_val = _safe_dt(yr, b, a, hh, mm, ss) if chosen == "DMY" else _safe_dt(yr, a, b, hh, mm, ss)
            parsed_out.append(dt_val)
        else:
            parsed_out.append(pd.to_datetime(str(tok), dayfirst=(global_default == "DMY"), errors="coerce"))

    return pd.Series(pd.to_datetime(parsed_out, errors="coerce"), index=series.index)

def clean_qty_abs(series):
    def _parse(v):
        s = str(v).strip().replace(",", ".")
        s = re.sub(r'[^0-9.\-]', '', s)
        if not s or s in {"-", ".", "-."}:
            return 0.0
        try:
            return abs(float(s))
        except ValueError:
            return 0.0
    return series.apply(_parse)

def norm_person_name(name_str):
    s = str(name_str).strip()
    if not s or s.lower() in {"nan", "none", "-", "null"}:
        return ""
    s = re.sub(r'^\d{5,}\s*[-–]\s*', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def is_placeholder_checker(name_str):
    s = norm_person_name(name_str)
    if not s:
        return True
    if re.match(r'^(opsi|option|pilihan|item|kolom|column)\s*\d*$', s, flags=re.I):
        return True
    if s.isdigit():
        return True
    return False

def fmt_num(val):
    if abs(val - round(val)) < 1e-6:
        return f"{int(round(val)):,}".replace(",", ".")
    return f"{val:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")

def df_to_md(df):
    if df.empty:
        return ""
    hdr = "| " + " | ".join(df.columns) + " |"
    sep = "| " + " | ".join(["---"] * len(df.columns)) + " |"
    rows = [
        "| " + " | ".join(str(v).replace("\r", "").replace("\n", " ").replace("|", "/") for v in r.values) + " |"
        for _, r in df.fillna("-").iterrows()
    ]
    return "\n".join([hdr, sep] + rows)

def _find_col(df, candidates, fallback=None):
    for cand in candidates:
        hit = next((c for c in df.columns if cand in c.lower()), None)
        if hit:
            return hit
    return fallback

def format_week_badge(monday_dt):
    sunday_dt = monday_dt + timedelta(days=6)
    _, iso_wk, _ = monday_dt.isocalendar()
    d1 = f"{monday_dt.day} {MONTH_SHORT_ID.get(monday_dt.month, '')}"
    d2 = f"{sunday_dt.day} {MONTH_SHORT_ID.get(sunday_dt.month, '')} {sunday_dt.year}"
    return f"Week {iso_wk} ({d1} – {d2})"

def dominant_with_count(series):
    vc = series.value_counts()
    if vc.empty:
        return "-"
    return f"{vc.index[0]} ({vc.iloc[0]}x)"

# =========================================================================
# GRAFIK BATANG 3D ANTI-TERPOTONG (LABEL NAMA BAWAH UTUH DI PC & HP)
# =========================================================================
def render_picking_3d_bars(items, color_hex="#e11d48", chart_id="pick3d"):
    if not items:
        return
    n = len(items)
    slot_w = 82 if n <= 6 else (56 if n <= 12 else 38)
    bar_w = 38 if n <= 6 else (26 if n <= 12 else 18)
    dx, dy = (10, 7) if n <= 10 else (7, 5)
    lbl_angle = 0 if n <= 8 else -32

    left_pad, right_pad, top_pad, plot_h, bottom_pad = 46, 24, 36, 175, 92
    plot_w = max(630, n * slot_w + 24)
    svg_w = left_pad + plot_w + right_pad
    base_y = top_pad + plot_h
    svg_h = base_y + bottom_pad

    max_v = max((float(it["value"]) for it in items), default=1.0)
    y_max = max(4.0, math.ceil(max_v * 1.18))

    bars_svg, grid_svg = [], []
    for i in range(5):
        ratio = i / 4.0
        gy = base_y - plot_h * ratio
        gv = fmt_num(y_max * ratio)
        grid_svg.append(
            f'<line x1="{left_pad}" y1="{gy:.1f}" x2="{left_pad + plot_w}" y2="{gy:.1f}" stroke="#e2e8f0" stroke-dasharray="3,3"/>'
            f'<text x="{left_pad - 8}" y="{gy + 4:.1f}" text-anchor="end" fill="#64748b" font-size="10.5" font-weight="600">{gv}</text>'
        )

    start_x = left_pad + (plot_w - n * slot_w) / 2.0
    for idx, it in enumerate(items):
        val = float(it["value"])
        h = max(3.0, (val / y_max) * plot_h) if val > 0 else 0.0
        x = start_x + idx * slot_w + (slot_w - bar_w) / 2.0
        y = base_y - h
        col = it.get("color", color_hex)
        safe_lbl = html.escape(str(it["label"]))
        safe_val = html.escape(str(it["header"]))
        safe_tip = html.escape(str(it.get("tooltip", f"{it['label']}: {it['header']}")), quote=True)

        front = f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{col}" rx="2"/>'
        top = f'<polygon points="{x:.1f},{y:.1f} {x+dx:.1f},{y-dy:.1f} {x+bar_w+dx:.1f},{y-dy:.1f} {x+bar_w:.1f},{y:.1f}" fill="{col}" opacity="0.78"/>'
        side = f'<polygon points="{x+bar_w:.1f},{y:.1f} {x+bar_w+dx:.1f},{y-dy:.1f} {x+bar_w+dx:.1f},{base_y-dy:.1f} {x+bar_w:.1f},{base_y:.1f}" fill="#0f172a" opacity="0.22"/>'

        hx, hy = x + bar_w / 2.0 + dx * 0.35, y - dy - 5
        if lbl_angle == 0:
            hdr = f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="800">{safe_val}</text>'
        else:
            hdr = f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="start" fill="#0f172a" font-size="10.5" font-weight="800" transform="rotate({lbl_angle} {hx:.1f} {hy:.1f})">{safe_val}</text>'

        lx, ly = x + bar_w / 2.0, base_y + 16
        if n <= 5:
            xlbl = f'<text x="{lx:.1f}" y="{ly+4:.1f}" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="700">{safe_lbl}</text>'
        else:
            xlbl = f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" fill="#1e293b" font-size="10.5" font-weight="600" transform="rotate(-42 {lx:.1f} {ly:.1f})">{safe_lbl}</text>'

        bars_svg.append(f'<g style="cursor:pointer"><title>{safe_tip}</title>{side}{front}{top}{hdr}</g>{xlbl}')

    svg_width_css = f"{svg_w}px" if n > 12 else "100%"
    components.html(
        f"""
        <div style="width:100%;overflow-x:auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;padding:8px 4px 4px 4px;box-sizing:border-box;">
          <svg viewBox="0 0 {svg_w} {svg_h}" style="width:{svg_width_css};height:315px;display:block;margin:0 auto;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
            {"".join(grid_svg)}
            <line x1="{left_pad}" y1="{base_y}" x2="{left_pad + plot_w}" y2="{base_y}" stroke="#cbd5e1" stroke-width="1.5"/>
            {"".join(bars_svg)}
          </svg>
        </div>
        """,
        height=345
    )

# =========================================================================
# INTI KALKULASI DATA ERROR PICKING (SELARAS DASHBOARD CANVA)
# =========================================================================
def prepare_picking_analytics_data(df_err_raw, df_identitas, df_pencapaian):
    df_source = ensure_unfiltered_picking_df(df_err_raw, SHEET_ID_DEFAULT)
    if df_source.empty:
        return None

    df = df_source.copy()
    ts_col = _find_col(df, ["timestamp", "tanggal", "waktu", "date"], df.columns[0])
    picker_col = _find_col(df, ["picker", "nama"], df.columns[1] if len(df.columns) > 1 else df.columns[0])
    err_col = _find_col(df, ["error type", "jenis", "error", "tipe"])
    qty_col = _find_col(df, ["qty", "jumlah", "box"])
    checker_col = _find_col(df, ["checker", "pengawas", "leader", "pencatat"])
    zona_col = _find_col(df, ["zona", "zone"])
    mid_col = _find_col(df, ["material", "mid"])
    desc_col = _find_col(df, ["desc", "produk", "barang"])
    wp_col = _find_col(df, ["wavepick", "wave"])

    df["DT"] = parse_mixed_dates(df[ts_col])
    df = df[df["DT"].notna()].copy()
    if df.empty:
        return None

    df["Date_Only"] = df["DT"].dt.date
    df["Year_Str"] = df["DT"].dt.year.astype(str)
    df["Month_Period"] = df["DT"].dt.to_period("M")
    df["Week_Start"] = df["Date_Only"].apply(lambda d: d - timedelta(days=d.weekday()))

    raw_pickers = df[picker_col].fillna("").apply(norm_person_name)
    raw_checkers = df[checker_col].fillna("").apply(norm_person_name) if checker_col else pd.Series([""] * len(df), index=df.index)

    canon_display = {}
    if not df_identitas.empty:
        id_nama_col = _find_col(df_identitas, ["nama"], df_identitas.columns[1] if len(df_identitas.columns) > 1 else df_identitas.columns[0])
        for v in df_identitas[id_nama_col].dropna():
            nm = norm_person_name(v)
            if nm:
                canon_display[nm.lower()] = nm

    for nm in list(raw_pickers) + list(raw_checkers):
        if nm and nm.lower() not in canon_display:
            canon_display[nm.lower()] = nm

    df["Picker_Clean"] = raw_pickers.apply(lambda s: canon_display.get(s.lower(), s) if s else "")
    df["Checker_Raw"] = raw_checkers
    df["Checker_Clean"] = raw_checkers.apply(
        lambda s: "" if is_placeholder_checker(s) else canon_display.get(s.lower(), s)
    )
    df["Error_Clean"] = df[err_col].fillna("LAINNYA").astype(str).str.strip().str.upper() if err_col else "ERROR"
    df["Zona_Clean"] = df[zona_col].fillna("-").astype(str).str.strip().str.upper() if zona_col else "-"
    df["Zona_Clean"] = df["Zona_Clean"].replace({"": "-", "NAN": "-", "NONE": "-"})
    df["Qty_Abs"] = clean_qty_abs(df[qty_col]) if qty_col else 1.0
    df["Wavepick_Clean"] = df[wp_col].fillna("-").astype(str).str.replace(r'\.0$', '', regex=True).str.strip() if wp_col else "-"
    df["MID_Clean"] = df[mid_col].fillna("-").astype(str).str.replace(r'\.0$', '', regex=True).str.strip() if mid_col else "-"
    df["Desc_Clean"] = df[desc_col].fillna("-").astype(str).str.strip() if desc_col else "-"

    # Roster Picker (Selaras 41 Roster Picker di ERROR PICKING)
    roster_pickers = {}
    for nm in df["Picker_Clean"].unique():
        if nm and nm != "-":
            roster_pickers[nm.lower()] = nm

    # Roster Checker: Prioritaskan seluruh Checker valid yang tercatat di ERROR PICKING (16 Checker seperti Canva)
    all_sheet_checkers = {}
    for nm in df["Checker_Clean"].unique():
        if nm:
            all_sheet_checkers[nm.lower()] = (nm, "CHECKER")

    never_error_identitas = {}
    outbound_checkers_id = {}
    if not df_identitas.empty:
        id_nama_col = _find_col(df_identitas, ["nama"], df_identitas.columns[1] if len(df_identitas.columns) > 1 else df_identitas.columns[0])
        id_job_col = _find_col(df_identitas, ["job", "jabatan", "posisi"])
        for _, r in df_identitas.iterrows():
            nm = norm_person_name(r.get(id_nama_col, ""))
            if not nm:
                continue
            nm_disp = canon_display.get(nm.lower(), nm)
            jb = str(r.get(id_job_col, "")).strip().upper() if id_job_col else ""
            if "CHECKER OUTBOUND" in jb:
                outbound_checkers_id[nm_disp.lower()] = (nm_disp, jb)
            elif ("ZONE" in jb or "PICKER" in jb) and ("PACKER" not in jb):
                if nm_disp.lower() not in roster_pickers:
                    never_error_identitas[nm_disp.lower()] = nm_disp

    # Jika sheet utuh (tidak terfilter 1 orang), gunakan daftar 16 Checker dari histori ERROR PICKING agar identik dengan Canva
    if len(all_sheet_checkers) >= 6:
        official_checkers = all_sheet_checkers
    else:
        official_checkers = dict(outbound_checkers_id)
        official_checkers.update(all_sheet_checkers)

    is_likely_filtered = (len(roster_pickers) <= 2 and len(df) < 80)

    return {
        "df": df,
        "pickers_roster": roster_pickers,
        "never_error_extra": never_error_identitas,
        "checkers_roster": official_checkers,
        "is_likely_filtered": is_likely_filtered,
    }

def compute_period_comparison(df_all, period_col, current_p, prev_p, label_curr, label_prev):
    sub_prev = df_all[(df_all[period_col] == prev_p) & (df_all["Picker_Clean"] != "")]
    sub_curr = df_all[(df_all[period_col] == current_p) & (df_all["Picker_Clean"] != "")]

    cnt_prev = sub_prev.groupby("Picker_Clean").size().to_dict()
    cnt_curr = sub_curr.groupby("Picker_Clean").size().to_dict()
    all_involved = sorted(set(cnt_prev.keys()) | set(cnt_curr.keys()))

    improved_rows = []
    increased_rows = []

    for picker_name in all_involved:
        p_val = cnt_prev.get(picker_name, 0)
        c_val = cnt_curr.get(picker_name, 0)
        diff = c_val - p_val

        if p_val > 0 and diff < 0:
            pct = abs(diff) / p_val * 100.0
            status = "🌟 Zero Error!" if c_val == 0 else f"📈 Turun {abs(diff)} Kasus"
            improved_rows.append({
                "Picker": picker_name,
                label_prev: f"{p_val} Kasus",
                label_curr: f"{c_val} Kasus",
                "Perubahan": f"{diff} (-{pct:.0f}%)",
                "Status": status,
                "_diff": diff,
                "_curr": c_val,
            })
        elif c_val > 0 and diff >= 0:
            if p_val == 0:
                chg_txt = f"+{c_val} (Baru)"
                st_txt = f"⚠️ Baru ({c_val} Kasus)"
            elif diff > 0:
                pct_up = diff / p_val * 100.0
                chg_txt = f"+{diff} (+{pct_up:.0f}%)"
                st_txt = f"🚨 Naik {diff} Kasus"
            else:
                chg_txt = "0 (Tetap)"
                st_txt = f"➖ Tetap ({c_val} Kasus)"

            increased_rows.append({
                "Picker": picker_name,
                label_prev: f"{p_val} Kasus",
                label_curr: f"{c_val} Kasus",
                "Perubahan": chg_txt,
                "Status": st_txt,
                "_curr": c_val,
                "_diff": diff,
            })

    df_imp = pd.DataFrame(improved_rows)
    if not df_imp.empty:
        df_imp = df_imp.sort_values(by=["_diff", "_curr"], ascending=[True, True]).drop(columns=["_diff", "_curr"])

    df_inc = pd.DataFrame(increased_rows)
    if not df_inc.empty:
        df_inc = df_inc.sort_values(by=["_curr", "_diff"], ascending=[False, False]).drop(columns=["_curr", "_diff"])

    return df_imp, df_inc

# =========================================================================
# TAMPILAN UI DASHBOARD ERROR PICKING (KARTU GAYA CANVA + PERINGATAN FILTER)
# =========================================================================
def render_error_picking_dashboard(df_err_raw, df_identitas, df_pencapaian):
    bundle = prepare_picking_analytics_data(df_err_raw, df_identitas, df_pencapaian)
    if not bundle:
        st.warning("Tab 'ERROR PICKING' masih kosong atau format tanggal belum terbaca.")
        return

    df_all = bundle["df"]
    pickers_roster = bundle["pickers_roster"]
    never_error_extra = bundle["never_error_extra"]
    checkers_roster = bundle["checkers_roster"]

    # Peringatan otomatis jika Google Sheet masih terkunci filter corong hijau pada 1 nama
    if bundle["is_likely_filtered"]:
        only_names = ", ".join(pickers_roster.values())
        st.warning(
            f"⚠️ **Filter Google Sheet Masih Menyala (`PICKER = {only_names}`)!**\n\n"
            "Saat ini Google Sheet hanya mengirimkan baris milik 1 nama karena ikon **Filter Corong Hijau** di sel **`B1` (`PICKER`)** "
            "pada tab **`ERROR PICKING`** (atau sheet sumber `IMPORTRANGE`-nya) masih aktif menyaring nama tersebut.\n\n"
            "👉 **Solusi:** Buka tab `ERROR PICKING` di Google Sheet → klik ikon **corong hijau** di kolom **`PICKER` (`B1`)** → "
            "klik **Pilih Semua (*Select All*)** → **OK**, lalu tekan tombol **🔄 Refresh** di kanan atas halaman ini."
        )

    week_counts = df_all.groupby("Week_Start").size().to_dict()
    weeks_desc = sorted(week_counts.keys(), reverse=True)
    month_counts = df_all.groupby("Month_Period").size().to_dict()
    months_desc = sorted(month_counts.keys(), reverse=True)

    f_col1, f_col2 = st.columns([1.15, 2.25])
    with f_col1:
        filter_mode = st.selectbox(
            "📅 Mode Periode:",
            ["Mingguan (Per Week)", "Bulanan", "Semua Minggu (All Weeks)", "Rentang Tanggal Manual"],
            index=0,
            key="ep_mode_v21"
        )

    period_title = ""
    if filter_mode == "Mingguan (Per Week)":
        week_labels = [f"{format_week_badge(w)} ({week_counts[w]})" for w in weeks_desc]
        with f_col2:
            picked_wk_lbl = st.selectbox("🗓️ Pilih Minggu:", week_labels, index=0, key="ep_wk_sel_v21")
        sel_wk = weeks_desc[week_labels.index(picked_wk_lbl)]
        df_f = df_all[df_all["Week_Start"] == sel_wk].copy()
        period_title = format_week_badge(sel_wk)

    elif filter_mode == "Bulanan":
        month_labels = [f"{MONTH_NAMES_ID.get(m.month, '')} {m.year} ({month_counts[m]})" for m in months_desc]
        with f_col2:
            picked_m_lbl = st.selectbox("🗓️ Pilih Bulan:", month_labels, index=0, key="ep_mo_sel_v21")
        sel_mo = months_desc[month_labels.index(picked_m_lbl)]
        df_f = df_all[df_all["Month_Period"] == sel_mo].copy()
        period_title = f"{MONTH_NAMES_ID.get(sel_mo.month, '')} {sel_mo.year}"

    elif filter_mode == "Semua Minggu (All Weeks)":
        with f_col2:
            st.info(f"Menampilkan keseluruhan histori: **{fmt_num(len(df_all))} Kasus** ({len(weeks_desc)} Minggu)")
        df_f = df_all.copy()
        period_title = "All Weeks"

    else:
        max_dt = df_all["Date_Only"].max()
        min_dt = max_dt - timedelta(days=6)
        with f_col2:
            d1_c, d2_c = st.columns(2)
            with d1_c:
                d_start = st.date_input("Dari:", value=min_dt, format="DD/MM/YYYY", key="ep_man_s21")
            with d2_c:
                d_end = st.date_input("Sampai:", value=max_dt, format="DD/MM/YYYY", key="ep_man_e21")
        df_f = df_all[(df_all["Date_Only"] >= d_start) & (df_all["Date_Only"] <= d_end)].copy()
        period_title = f"{d_start.strftime('%d/%m/%Y')} – {d_end.strftime('%d/%m/%Y')}"

    if df_f.empty:
        st.info("Tidak ada catatan Error Picking pada periode tersebut.")
        return

    # Kalkulasi 5 Kartu KPI Gaya Canva (Tanpa Panah Hijau / Teks Terpotong)
    total_kasus = len(df_f)
    total_qty = df_f["Qty_Abs"].sum()

    err_vc = df_f["Error_Clean"].value_counts()
    top_err_name = err_vc.index[0] if not err_vc.empty else "-"
    top_err_cnt = int(err_vc.iloc[0]) if not err_vc.empty else 0
    top_err_pct = (top_err_cnt / total_kasus * 100.0) if total_kasus > 0 else 0.0

    df_valid_p = df_f[df_f["Picker_Clean"] != ""]
    p_vc = df_valid_p["Picker_Clean"].value_counts()
    top_picker_name = p_vc.index[0] if not p_vc.empty else "-"
    top_picker_cnt = int(p_vc.iloc[0]) if not p_vc.empty else 0

    err_pickers_lower = {p.lower() for p in df_valid_p["Picker_Clean"].unique()}
    pickers_with_err_cnt = len(err_pickers_lower)
    total_roster_cnt = len(pickers_roster)
    zero_in_period_names = sorted([disp for kl, disp in pickers_roster.items() if kl not in err_pickers_lower])

    active_chk_lower = {c.lower() for c in df_f["Checker_Clean"].unique() if c}
    active_official_chk = [disp for kl, (disp, _) in checkers_roster.items() if kl in active_chk_lower]
    inactive_official_chk = [disp for kl, (disp, _) in checkers_roster.items() if kl not in active_chk_lower]

    invalid_mask = (df_f["Checker_Clean"] == "") | (df_f["Wavepick_Clean"].isin(["", "-", "0", "000", "0000", "00000"]))
    df_invalid_records = df_f[invalid_mask].copy()

    st.markdown(
        f"""
        <style>
          .ep-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(136px, 1fr));
            gap: 10px;
            margin: 8px 0 14px 0;
          }}
          .ep-kpi-card {{
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 11px 12px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
          }}
          .ep-kpi-lbl {{
            font-size: 0.68rem;
            font-weight: 700;
            color: #64748b;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            margin-bottom: 4px;
          }}
          .ep-kpi-val {{
            font-size: 1.18rem;
            font-weight: 800;
            color: #0f172a;
            line-height: 1.2;
            word-break: break-word;
          }}
          .ep-kpi-sub {{
            font-size: 0.73rem;
            font-weight: 600;
            color: #64748b;
            margin-top: 4px;
          }}
        </style>
        <div class="ep-kpi-grid">
          <div class="ep-kpi-card" style="border-top:3px solid #ef4444;">
            <div class="ep-kpi-lbl">Total Incidents</div>
            <div class="ep-kpi-val">{fmt_num(total_kasus)}</div>
            <div class="ep-kpi-sub">{fmt_num(total_qty)} Box selisih</div>
          </div>
          <div class="ep-kpi-card" style="border-top:3px solid #f59e0b;">
            <div class="ep-kpi-lbl">Top Error Type</div>
            <div class="ep-kpi-val" style="font-size:0.98rem;">{html.escape(str(top_err_name))}</div>
            <div class="ep-kpi-sub">{top_err_cnt} kasus ({top_err_pct:.0f}%)</div>
          </div>
          <div class="ep-kpi-card" style="border-top:3px solid #e11d48;">
            <div class="ep-kpi-lbl">Top Picker</div>
            <div class="ep-kpi-val" style="font-size:1.02rem;">{html.escape(str(top_picker_name))}</div>
            <div class="ep-kpi-sub">{top_picker_cnt} kasus tercatat</div>
          </div>
          <div class="ep-kpi-card" style="border-top:3px solid #6366f1;">
            <div class="ep-kpi-lbl">Pickers Error</div>
            <div class="ep-kpi-val" style="color:#4f46e5;">{pickers_with_err_cnt}</div>
            <div class="ep-kpi-sub">dari {total_roster_cnt} roster picker</div>
          </div>
          <div class="ep-kpi-card" style="border-top:3px solid #10b981;">
            <div class="ep-kpi-lbl">Zero in Period</div>
            <div class="ep-kpi-val" style="color:#059669;">{len(zero_in_period_names)}</div>
            <div class="ep-kpi-sub">0 kesalahan tercatat</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    t_picker, t_eval, t_zero, t_chk, t_trend = st.tabs([
        f"👥 Picker Error ({pickers_with_err_cnt})",
        "📊 Naik vs Improve",
        f"🛡️ Zero Error ({len(zero_in_period_names)})",
        f"🕵️ Checker ({len(active_official_chk)}/{len(checkers_roster)})",
        "📈 Grafik Tren"
    ])

    with t_picker:
        if not df_valid_p.empty:
            ranking_all = df_valid_p.groupby("Picker_Clean", as_index=False).agg(
                Total_Kasus=("Error_Clean", "count"),
                Selisih_Box=("Qty_Abs", "sum"),
                Jenis_Dominan=("Error_Clean", dominant_with_count),
                Zona_Utama=("Zona_Clean", lambda s: s.value_counts().index[0] if not s.empty else "-")
            ).sort_values(by=["Total_Kasus", "Selisih_Box"], ascending=[False, False]).reset_index(drop=True)
            ranking_all.insert(0, "Rank", range(1, len(ranking_all) + 1))

            st.markdown(f"**🔟 Grafik Top 10 Picker Error — {period_title}**")
            top10_chart = ranking_all.head(10)
            items_p = [{
                "label": str(r["Picker_Clean"])[:17],
                "value": float(r["Total_Kasus"]),
                "header": fmt_num(r["Total_Kasus"]),
                "color": "#e11d48",
                "tooltip": f"#{r['Rank']} {r['Picker_Clean']}: {r['Total_Kasus']} Kasus ({r['Jenis_Dominan']})"
            } for _, r in top10_chart.iterrows()]
            render_picking_3d_bars(items_p, color_hex="#e11d48", chart_id="ep_top10_v21")

            st.markdown(f"**📋 Daftar Picker dengan Error ({len(ranking_all)} Orang — {period_title})**")
            disp_rank = ranking_all.copy()
            disp_rank["Selisih_Box"] = disp_rank["Selisih_Box"].apply(lambda x: f"{fmt_num(x)} Box")
            disp_rank.columns = ["#", "Nama Picker", "Jumlah Error", "Total Qty", "Dominant Error", "Zona"]
            st.dataframe(disp_rank, hide_index=True, use_container_width=True)

        c_et, c_zn = st.columns(2)
        with c_et:
            st.markdown("**📌 Komposisi Error Types**")
            grp_et = df_f.groupby("Error_Clean", as_index=False).agg(
                Kasus=("Error_Clean", "count"),
                Qty=("Qty_Abs", "sum")
            ).sort_values("Kasus", ascending=False)
            grp_et["Porsi"] = grp_et["Kasus"].apply(lambda c: f"{(c / total_kasus * 100):.0f}%")
            grp_et["Qty"] = grp_et["Qty"].apply(lambda q: f"{fmt_num(q)} Unit")
            grp_et = grp_et[["Error_Clean", "Kasus", "Porsi", "Qty"]]
            grp_et.columns = ["Jenis Kesalahan", "Kasus", "Porsi", "Qty"]
            st.dataframe(grp_et, hide_index=True, use_container_width=True)

        with c_zn:
            st.markdown("**📍 Zona Paling Rawan Error**")
            grp_zn = df_f[df_f["Zona_Clean"] != "-"].groupby("Zona_Clean", as_index=False).agg(
                Kasus=("Error_Clean", "count"),
                Qty=("Qty_Abs", "sum")
            ).sort_values("Kasus", ascending=False).head(10)
            grp_zn["Qty"] = grp_zn["Qty"].apply(lambda q: f"{fmt_num(q)} Unit")
            grp_zn.columns = ["Zona", "Kasus", "Qty"]
            st.dataframe(grp_zn, hide_index=True, use_container_width=True)

    with t_eval:
        if len(weeks_desc) >= 2:
            if filter_mode == "Mingguan (Per Week)":
                idx_w = weeks_desc.index(sel_wk)
                w_curr = sel_wk
                w_prev = weeks_desc[idx_w + 1] if idx_w + 1 < len(weeks_desc) else weeks_desc[-1]
            else:
                w_curr, w_prev = weeks_desc[0], weeks_desc[1]

            if w_curr != w_prev:
                lbl_wc = f"Mgg {w_curr.strftime('%d/%m')}"
                lbl_wp = f"Mgg {w_prev.strftime('%d/%m')}"
                st.markdown(f"**📅 Evaluasi Mingguan: {format_week_badge(w_prev)} vs {format_week_badge(w_curr)}**")
                df_imp_w, df_inc_w = compute_period_comparison(df_all, "Week_Start", w_curr, w_prev, lbl_wc, lbl_wp)

                col_inc, col_imp = st.columns(2)
                with col_inc:
                    st.markdown(f"**🚨 Kasus Naik / Tetap / Baru ({len(df_inc_w)} Orang)**")
                    if not df_inc_w.empty:
                        st.dataframe(df_inc_w, hide_index=True, use_container_width=True)
                    else:
                        st.success("Tidak ada kenaikan kasus minggu ini.")
                with col_imp:
                    st.markdown(f"**🌟 Paling Improve / Kasus Turun ({len(df_imp_w)} Orang)**")
                    if not df_imp_w.empty:
                        st.dataframe(df_imp_w, hide_index=True, use_container_width=True)
                    else:
                        st.info("Belum ada penurunan kasus pada data yang tersedia.")
            else:
                st.info("Ini adalah minggu paling awal di database.")

        st.markdown("---")
        if len(months_desc) >= 2:
            m_curr, m_prev = months_desc[0], months_desc[1]
            lbl_mc = f"{MONTH_SHORT_ID.get(m_curr.month, '')} {m_curr.year}"
            lbl_mp = f"{MONTH_SHORT_ID.get(m_prev.month, '')} {m_prev.year}"
            st.markdown(f"**🗓️ Evaluasi Bulanan: {lbl_mp} vs {lbl_mc}**")
            df_imp_m, df_inc_m = compute_period_comparison(df_all, "Month_Period", m_curr, m_prev, lbl_mc, lbl_mp)

            cm1, cm2 = st.columns(2)
            with cm1:
                st.markdown(f"**🚨 Naik / Tetap Bulan Ini ({len(df_inc_m)} Orang)**")
                if not df_inc_m.empty:
                    st.dataframe(df_inc_m, hide_index=True, use_container_width=True)
            with cm2:
                st.markdown(f"**🌟 Paling Improve Bulan Ini ({len(df_imp_m)} Orang)**")
                if not df_imp_m.empty:
                    st.dataframe(df_imp_m, hide_index=True, use_container_width=True)
                else:
                    st.info("Belum ada penurunan kasus bulanan.")

    with t_zero:
        st.markdown(f"**🛡️ Picker Tanpa Kesalahan pada {period_title} ({len(zero_in_period_names)} dari {total_roster_cnt} Roster Picker)**")
        if zero_in_period_names:
            df_z = pd.DataFrame({
                "No": range(1, len(zero_in_period_names) + 1),
                "Nama Picker": zero_in_period_names,
                "Status Periode": ["✅ 0 Errors"] * len(zero_in_period_names)
            })
            st.dataframe(df_z, hide_index=True, use_container_width=True)
        else:
            st.info("0 Picker tanpa kesalahan pada data yang terbaca saat ini.")

        if not bundle["is_likely_filtered"]:
            st.caption(f"📌 *Never on Error List (All-Time di tab IDENTITAS Zona non-Packer): **{len(never_error_extra)} Orang***")

    with t_chk:
        df_valid_chk = df_f[df_f["Checker_Clean"] != ""]
        chk_counts = df_valid_chk["Checker_Clean"].value_counts()

        c_ca1, c_ca2 = st.columns(2)
        with c_ca1:
            st.markdown(f"**✅ Checker Aktif Mencatat ({len(chk_counts)} Orang)**")
            if not chk_counts.empty:
                df_ca = chk_counts.reset_index()
                df_ca.columns = ["Nama Checker", "Temuan Dicatat"]
                st.dataframe(df_ca, hide_index=True, use_container_width=True)
            else:
                st.warning("Belum ada nama Checker valid pada periode ini.")

        with c_ca2:
            st.markdown(f"**⏳ Checker Tidak Aktif / 0 Catatan ({len(inactive_official_chk)} Orang)**")
            if inactive_official_chk:
                st.dataframe(
                    pd.DataFrame({"Checker Terdaftar (0 Input)": sorted(inactive_official_chk)}),
                    hide_index=True,
                    use_container_width=True
                )
            else:
                st.success("Seluruh Checker terdaftar aktif mencatat pada periode ini!")

        if not df_invalid_records.empty:
            with st.expander(f"📋 Error Checking / Input Perlu Dirapikan ({len(df_invalid_records)} Baris — misal 'Opsi 25' atau Wavepick 0000)"):
                show_inv = pd.DataFrame({
                    "Tanggal": df_invalid_records["DT"].dt.strftime("%d/%m/%Y %H:%M"),
                    "Picker": df_invalid_records["Picker_Clean"],
                    "Error": df_invalid_records["Error_Clean"],
                    "Wavepick": df_invalid_records["Wavepick_Clean"],
                    "Isi Checker": df_invalid_records["Checker_Raw"].replace("", "(Kosong)")
                })
                st.dataframe(show_inv, hide_index=True, use_container_width=True)

    with t_trend:
        gran = st.radio(
            "Skala Tren:",
            ["Minggu ke Minggu", "Hari ke Hari (Periode Terpilih)", "Bulan ke Bulan"],
            horizontal=True,
            key="ep_trend_gran_v21"
        )
        if gran == "Minggu ke Minggu":
            grp_w = df_all.groupby("Week_Start", as_index=False).agg(Kasus=("Error_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Week_Start").tail(12)
            items_w = [{
                "label": f"W{r['Week_Start'].isocalendar().week} ({r['Week_Start'].strftime('%d/%m')})",
                "value": float(r["Kasus"]),
                "header": fmt_num(r["Kasus"]),
                "tooltip": f"{format_week_badge(r['Week_Start'])}: {r['Kasus']} Kasus ({fmt_num(r['Qty'])} Unit)"
            } for _, r in grp_w.iterrows()]
            render_picking_3d_bars(items_w, color_hex="#2563eb", chart_id="ep_tr_wk21")

        elif gran == "Hari ke Hari (Periode Terpilih)":
            grp_d = df_f.groupby("Date_Only", as_index=False).agg(Kasus=("Error_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Date_Only")
            items_d = [{
                "label": r["Date_Only"].strftime("%d/%m"),
                "value": float(r["Kasus"]),
                "header": fmt_num(r["Kasus"]),
                "tooltip": f"{r['Date_Only'].strftime('%d/%m/%Y')}: {r['Kasus']} Kasus ({fmt_num(r['Qty'])} Unit)"
            } for _, r in grp_d.iterrows()]
            render_picking_3d_bars(items_d, color_hex="#dc2626", chart_id="ep_tr_dy21")

        else:
            grp_m = df_all.groupby("Month_Period", as_index=False).agg(Kasus=("Error_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Month_Period")
            items_m = [{
                "label": f"{MONTH_SHORT_ID.get(r['Month_Period'].month, '')} {r['Month_Period'].year}",
                "value": float(r["Kasus"]),
                "header": fmt_num(r["Kasus"]),
                "tooltip": f"{MONTH_NAMES_ID.get(r['Month_Period'].month, '')} {r['Month_Period'].year}: {r['Kasus']} Kasus"
            } for _, r in grp_m.iterrows()]
            render_picking_3d_bars(items_m, color_hex="#7c3aed", chart_id="ep_tr_mo21")

# =========================================================================
# KONTEKS PINTAR UNTUK CHATBOT AI (ULANG TAHUN + ANALISA MINGGUAN PER NAMA)
# =========================================================================
def get_identitas_birthday_and_self_context(df_identitas, query_str, user_nik, user_nama):
    if df_identitas.empty:
        return ""
    q_low = query_str.lower()
    parts = []

    df_id = df_identitas.copy()
    if not any(k in q_low for k in ["ktp", "bpjs"]):
        drop_c = [c for c in df_id.columns if any(p in c.lower() for p in ["ktp", "bpjs"])]
        if drop_c:
            df_id = df_id.drop(columns=drop_c)

    nik_col = _find_col(df_id, ["nik"], df_id.columns[0])
    nama_col = _find_col(df_id, ["nama"], df_id.columns[1] if len(df_id.columns) > 1 else df_id.columns[0])
    dob_col = _find_col(df_id, ["tanggal lahir", "tgl lahir", "lahir"])

    df_id[nik_col] = df_id[nik_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()

    if any(re.search(rf'\b{w}\b', q_low) for w in ["saya", "aku", "gue", "pribadi"]):
        me_df = df_id[df_id[nik_col] == str(user_nik).strip()]
        if not me_df.empty:
            parts.append(f"\n--- DATA PROFIL PENGGUNA YANG SEDANG LOGIN ({user_nama} / NIK {user_nik}) ---\n" + df_to_md(me_df))

    if dob_col and any(k in q_low for k in ["ulang tahun", "ultah", "lahir", "kelahiran", "birthday"]):
        wib_now = datetime.now(timezone(timedelta(hours=7))).date()
        parsed_dob = parse_mixed_dates(df_id[dob_col])
        df_id["_dob_dt"] = parsed_dob
        valid_dob = df_id[df_id["_dob_dt"].notna()].copy()

        target_month, target_day = None, None
        for m_word, m_idx in MONTH_LOOKUP_ID.items():
            if re.search(rf'\b{m_word}\b', q_low):
                target_month = m_idx
                break

        if "hari ini" in q_low:
            target_month, target_day = wib_now.month, wib_now.day
        elif target_month is None and ("bulan ini" in q_low or "sekarang" in q_low):
            target_month = wib_now.month
        elif target_month is None and "bulan depan" in q_low:
            target_month = 1 if wib_now.month == 12 else wib_now.month + 1

        if target_month is not None and not valid_dob.empty:
            matched = valid_dob[valid_dob["_dob_dt"].dt.month == target_month].copy()
            if target_day is not None:
                matched = matched[matched["_dob_dt"].dt.day == target_day].copy()

            m_label = MONTH_NAMES_ID.get(target_month, str(target_month))
            if matched.empty:
                parts.append(f"\n--- HASIL CEK ULANG TAHUN TAB IDENTITAS BULAN {m_label.upper()}: 0 ORANG ---\n")
            else:
                matched["Hari_Ultah"] = matched["_dob_dt"].dt.day
                matched = matched.sort_values("Hari_Ultah")
                out_bday = pd.DataFrame({
                    "Tanggal": matched["_dob_dt"].apply(lambda d: f"{d.day} {MONTH_NAMES_ID.get(d.month, '')}"),
                    "Nama": matched[nama_col],
                    "NIK": matched[nik_col],
                    "Jabatan/Zona": matched[_find_col(matched, ["job", "jabatan"], nama_col)],
                })
                parts.append(
                    f"\n--- DAFTAR KARYAWAN ULANG TAHUN BULAN {m_label.upper()} (DITEMUKAN {len(out_bday)} ORANG) ---\n"
                    + df_to_md(out_bday)
                )

    return "\n".join(parts)

def get_error_picking_ai_context(df_err_raw, df_identitas, df_pencapaian, query_str=""):
    bundle = prepare_picking_analytics_data(df_err_raw, df_identitas, df_pencapaian)
    if not bundle:
        return "\n--- DATA ERROR PICKING: Tab kosong atau tidak ditemukan ---\n"

    df_all = bundle["df"]
    pickers_roster = bundle["pickers_roster"]
    checkers_roster = bundle["checkers_roster"]
    q_low = str(query_str).lower()

    weeks_desc = sorted(df_all["Week_Start"].unique().tolist(), reverse=True)
    months_desc = sorted(df_all["Month_Period"].unique().tolist(), reverse=True)
    curr_wk = weeks_desc[0]
    prev_wk = weeks_desc[1] if len(weeks_desc) >= 2 else None
    curr_mo = months_desc[0]

    df_curr_wk = df_all[df_all["Week_Start"] == curr_wk]
    df_curr_mo = df_all[df_all["Month_Period"] == curr_mo]

    lines = [
        "\n--- ANALISA LENGKAP ERROR PICKING DC MARUNDA ---",
        f"Total Semua Minggu (All Weeks): {len(df_all)} Kasus | Roster Picker: {len(pickers_roster)} Orang | Minggu Aktif Terbaru: {format_week_badge(curr_wk)} ({len(df_curr_wk)} Kasus)"
    ]

    if bundle["is_likely_filtered"]:
        lines.append("⚠️ CATATAN SISTEM: Tab ERROR PICKING di Google Sheet saat ini sedang terfilter pada 1 nama saja. Ingatkan pengguna untuk mematikan filter corong hijau di kolom PICKER pada Google Sheet jika ingin melihat data seluruh karyawan.")

    matched_people = []
    for kl, disp_nm in pickers_roster.items():
        name_parts = [p for p in kl.split() if len(p) >= 3]
        if kl in q_low or (name_parts and all(p in q_low for p in name_parts[:2])):
            matched_people.append(disp_nm)

    for person_nm in matched_people[:3]:
        p_all = df_all[df_all["Picker_Clean"].str.lower() == person_nm.lower()].sort_values("DT", ascending=False)
        p_w_curr = p_all[p_all["Week_Start"] == curr_wk]
        p_w_prev = p_all[p_all["Week_Start"] == prev_wk] if prev_wk else pd.DataFrame()
        p_m_curr = p_all[p_all["Month_Period"] == curr_mo]

        lines.append(
            f"\n[DATA KHUSUS PICKER '{person_nm}']: "
            f"Minggu Ini ({format_week_badge(curr_wk)}) = {len(p_w_curr)} KALI | "
            + (f"Minggu Lalu ({format_week_badge(prev_wk)}) = {len(p_w_prev)} KALI | " if prev_wk else "")
            + f"Bulan Ini ({MONTH_NAMES_ID.get(curr_mo.month, '')} {curr_mo.year}) = {len(p_m_curr)} KALI | "
            f"Total All-Time = {len(p_all)} KALI."
        )
        if not p_all.empty:
            rec_logs = pd.DataFrame({
                "Waktu": p_all["DT"].head(12).dt.strftime("%d/%m/%Y %H:%M"),
                "Error_Type": p_all["Error_Clean"].head(12),
                "Wavepick": p_all["Wavepick_Clean"].head(12),
                "Produk": p_all["Desc_Clean"].head(12),
                "Qty": p_all["Qty_Abs"].head(12).apply(fmt_num),
                "Checker": p_all["Checker_Raw"].head(12).replace("", "-")
            })
            lines.append(f"[12 CATATAN TERBARU '{person_nm}']:\n" + df_to_md(rec_logs))

    df_cw_p = df_curr_wk[df_curr_wk["Picker_Clean"] != ""]
    if not df_cw_p.empty:
        cw_rank = df_cw_p.groupby("Picker_Clean", as_index=False).agg(
            Kasus_Minggu_Ini=("Error_Clean", "count"),
            Total_Qty=("Qty_Abs", "sum"),
            Dominant=("Error_Clean", dominant_with_count),
            Zona=("Zona_Clean", lambda s: s.value_counts().index[0])
        ).sort_values(["Kasus_Minggu_Ini", "Total_Qty"], ascending=[False, False])
        cw_rank["Total_Qty"] = cw_rank["Total_Qty"].apply(fmt_num)
        lines.append(f"\n[PERINGKAT LENGKAP PICKER ERROR MINGGU INI — {format_week_badge(curr_wk)} (TOTAL {len(df_curr_wk)} KASUS, {len(cw_rank)} PICKER)]:\n" + df_to_md(cw_rank))

        cw_err_low = {p.lower() for p in df_cw_p["Picker_Clean"].unique()}
        cw_zero = sorted([disp for kl, disp in pickers_roster.items() if kl not in cw_err_low])
        lines.append(f"\n[ZERO ERROR MINGGU INI ({len(cw_zero)} DARI {len(pickers_roster)} ROSTER PICKER)]:\n" + ", ".join(cw_zero))

    if prev_wk:
        imp_w, inc_w = compute_period_comparison(df_all, "Week_Start", curr_wk, prev_wk, "Minggu_Ini", "Minggu_Lalu")
        if not inc_w.empty:
            lines.append(f"\n[PICKER KASUS NAIK / TERTINGGI MINGGU INI ({format_week_badge(curr_wk)})]:\n" + df_to_md(inc_w.head(12)))
        if not imp_w.empty:
            lines.append(f"\n[PICKER PALING IMPROVE / KASUS TURUN MINGGU INI]:\n" + df_to_md(imp_w.head(12)))

    grp_w = df_all.groupby("Week_Start", as_index=False).agg(Total_Kasus=("Error_Clean", "count"), Total_Qty=("Qty_Abs", "sum")).sort_values("Week_Start", ascending=False).head(8)
    grp_w["Minggu"] = grp_w["Week_Start"].apply(format_week_badge)
    grp_w["Total_Qty"] = grp_w["Total_Qty"].apply(fmt_num)
    lines.append("\n[REKAP TREN 8 MINGGU TERAKHIR]:\n" + df_to_md(grp_w[["Minggu", "Total_Kasus", "Total_Qty"]]))

    grp_m = df_all.groupby("Month_Period", as_index=False).agg(Total_Kasus=("Error_Clean", "count"), Total_Qty=("Qty_Abs", "sum")).sort_values("Month_Period")
    grp_m["Bulan"] = grp_m["Month_Period"].apply(lambda p: f"{MONTH_NAMES_ID.get(p.month, '')} {p.year}")
    grp_m["Total_Qty"] = grp_m["Total_Qty"].apply(fmt_num)
    lines.append("\n[REKAP TREN BULANAN]:\n" + df_to_md(grp_m[["Bulan", "Total_Kasus", "Total_Qty"]]))

    df_cm_p = df_curr_mo[df_curr_mo["Picker_Clean"] != ""]
    if not df_cm_p.empty:
        top_mo = df_cm_p.groupby("Picker_Clean", as_index=False).agg(Kasus_Bulan_Ini=("Error_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Kasus_Bulan_Ini", ascending=False).head(10)
        top_mo["Qty"] = top_mo["Qty"].apply(fmt_num)
        lines.append(f"\n[TOP 10 PICKER ERROR BULAN {MONTH_NAMES_ID.get(curr_mo.month, '').upper()} {curr_mo.year}]:\n" + df_to_md(top_mo))

    df_all_p = df_all[df_all["Picker_Clean"] != ""]
    if not df_all_p.empty:
        top_all = df_all_p.groupby("Picker_Clean", as_index=False).agg(Kasus_All_Time=("Error_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Kasus_All_Time", ascending=False).head(10)
        top_all["Qty"] = top_all["Qty"].apply(fmt_num)
        lines.append("\n[TOP 10 PICKER ERROR SEPANJANG WAKTU (ALL WEEKS)]:\n" + df_to_md(top_all))

    cw_chk = df_curr_wk[df_curr_wk["Checker_Clean"] != ""]
    act_cw_low = {c.lower() for c in cw_chk["Checker_Clean"].unique()}
    inact_cw = sorted([disp for kl, (disp, _) in checkers_roster.items() if kl not in act_cw_low])
    if not cw_chk.empty:
        grp_c = cw_chk.groupby("Checker_Clean", as_index=False).agg(Catatan_Minggu_Ini=("Error_Clean", "count")).sort_values("Catatan_Minggu_Ini", ascending=False)
        lines.append(f"\n[CHECKER AKTIF MINGGU INI ({len(grp_c)} ORANG)]:\n" + df_to_md(grp_c))
    if inact_cw:
        lines.append(f"\n[CHECKER TIDAK AKTIF / 0 CATATAN MINGGU INI ({len(inact_cw)} ORANG)]:\n" + ", ".join(inact_cw))

    return "\n".join(lines)
