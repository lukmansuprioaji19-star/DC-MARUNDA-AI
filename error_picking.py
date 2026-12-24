import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import re
import html
import math
from datetime import datetime, timezone, timedelta

MONTH_NAMES_ID = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
    5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
    9: "September", 10: "Oktober", 11: "November", 12: "Desember"
}

MONTH_LOOKUP_ID = {
    "januari": 1, "jan": 1, "februari": 2, "feb": 2, "maret": 3, "mar": 3,
    "april": 4, "apr": 4, "mei": 5, "may": 5, "juni": 6, "jun": 6,
    "juli": 7, "jul": 7, "agustus": 8, "agu": 8, "ags": 8,
    "september": 9, "sep": 9, "oktober": 10, "okt": 10,
    "november": 11, "nov": 11, "desember": 12, "des": 12
}

def parse_mixed_dates(series):
    """Mendeteksi otomatis format MM/DD/YYYY (Google Forms) vs DD/MM/YYYY pada kolom tanggal."""
    s_clean = series.fillna("").astype(str).str.strip()
    p1_gt12, p2_gt12 = 0, 0
    for val in s_clean:
        m = re.match(r'^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})', val)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a > 12 and b <= 12:
                p1_gt12 += 1
            elif b > 12 and a <= 12:
                p2_gt12 += 1

    prefer_dayfirst = True if p1_gt12 > p2_gt12 else False
    parsed = pd.to_datetime(s_clean, dayfirst=prefer_dayfirst, errors="coerce")
    mask_na = parsed.isna() & (s_clean != "")
    if mask_na.any():
        parsed.loc[mask_na] = pd.to_datetime(s_clean[mask_na], dayfirst=(not prefer_dayfirst), errors="coerce")
    return parsed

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
    # Bersihkan format '51040186 - Nama Karyawan' dari tab PENCAPAIAN
    s = re.sub(r'^\d{5,}\s*[-–]\s*', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s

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

# =========================================================================
# GRAFIK 3D RINGAN UNTUK DASHBOARD ERROR PICKING
# =========================================================================
def render_picking_3d_bars(items, color_hex="#dc2626", chart_id="pick3d"):
    if not items:
        return
    n = len(items)
    slot_w = 88 if n <= 6 else (50 if n <= 14 else 32)
    bar_w = 40 if n <= 6 else (24 if n <= 14 else 16)
    dx, dy = (12, 9) if n <= 10 else (7, 6)
    lbl_angle = 0 if n <= 6 else -38

    left_pad, right_pad, top_pad, plot_h, bottom_pad = 54, 30, 56, 205, 88
    plot_w = max(440, n * slot_w + 20)
    svg_w = left_pad + plot_w + right_pad
    base_y = top_pad + plot_h
    svg_h = base_y + bottom_pad

    max_v = max((float(it["value"]) for it in items), default=1.0)
    y_max = max(4.0, math.ceil(max_v * 1.15))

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

        hx, hy = x + bar_w / 2.0 + dx * 0.4, y - dy - 5
        if lbl_angle == 0:
            hdr = f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="middle" fill="#0f172a" font-size="11.5" font-weight="800">{safe_val}</text>'
        else:
            hdr = f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="start" fill="#0f172a" font-size="10.5" font-weight="800" transform="rotate({lbl_angle} {hx:.1f} {hy:.1f})">{safe_val}</text>'

        lx, ly = x + bar_w / 2.0, base_y + 15
        if n <= 6:
            xlbl = f'<text x="{lx:.1f}" y="{ly+4:.1f}" text-anchor="middle" fill="#1e293b" font-size="11" font-weight="700">{safe_lbl}</text>'
        else:
            xlbl = f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" fill="#334155" font-size="10" font-weight="600" transform="rotate(-50 {lx:.1f} {ly:.1f})">{safe_lbl}</text>'

        bars_svg.append(f'<g class="b3d" title="{safe_tip}">{side}{front}{top}{hdr}</g>{xlbl}')

    components.html(
        f"""
        <div style="width:100%;overflow-x:auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;padding:4px 0;">
          <svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%;min-width:{min(svg_w, 620) if n > 9 else 300}px;height:auto;display:block;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
            {"".join(grid_svg)}
            <line x1="{left_pad}" y1="{base_y}" x2="{left_pad + plot_w}" y2="{base_y}" stroke="#cbd5e1" stroke-width="1.5"/>
            {"".join(bars_svg)}
          </svg>
        </div>
        """,
        height=385
    )

# =========================================================================
# INTI KALKULASI DATA ERROR PICKING + CROSS-CHECK IDENTITAS
# =========================================================================
def prepare_picking_Analytics_data(df_err_raw, df_identitas, df_pencapaian):
    if df_err_raw.empty:
        return None

    df = df_err_raw.copy()
    ts_col = _find_col(df, ["timestamp", "tanggal", "waktu", "date"], df.columns[0])
    picker_col = _find_col(df, ["picker", "nama"], df.columns[1] if len(df.columns) > 1 else df.columns[0])
    err_col = _find_col(df, ["error type", "jenis", "error", "tipe"])
    qty_col = _find_col(df, ["qty", "jumlah", "box"])
    checker_col = _find_col(df, ["checker", "pengawas", "leader", "pencatat"])
    zona_col = _find_col(df, ["zona", "zone"])
    mid_col = _find_col(df, ["material", "mid"])
    desc_col = _find_col(df, ["desc", "produk", "barang"])

    df["DT"] = parse_mixed_dates(df[ts_col])
    df = df[df["DT"].notna()].copy()
    if df.empty:
        return None

    df["Date_Only"] = df["DT"].dt.date
    df["Year_Str"] = df["DT"].dt.year.astype(str)
    df["Month_Period"] = df["DT"].dt.to_period("M")
    df["Week_Start"] = df["DT"].dt.to_period("W-SUN").apply(lambda p: p.start_time.date())
    df["Picker_Clean"] = df[picker_col].fillna("").apply(norm_person_name)
    df["Checker_Clean"] = df[checker_col].fillna("").apply(norm_person_name) if checker_col else ""
    df["Error_Clean"] = df[err_col].fillna("LAINNYA").astype(str).str.strip().str.upper() if err_col else "ERROR"
    df["Zona_Clean"] = df[zona_col].fillna("-").astype(str).str.strip().str.upper() if zona_col else "-"
    df["Qty_Abs"] = clean_qty_abs(df[qty_col]) if qty_col else 1.0

    # Bangun daftar referensi Picker Aktif & Pengawas/Checker dari IDENTITAS & PENCAPAIAN
    all_pickers_pool = {}
    all_checkers_pool = {}

    if not df_identitas.empty:
        id_nama_col = _find_col(df_identitas, ["nama"], df_identitas.columns[1] if len(df_identitas.columns) > 1 else df_identitas.columns[0])
        id_job_col = _find_col(df_identitas, ["job", "jabatan", "posisi"])
        for _, r in df_identitas.iterrows():
            nm = norm_person_name(r.get(id_nama_col, ""))
            if not nm or nm.lower() == "nan":
                continue
            jb = str(r.get(id_job_col, "")).strip().upper() if id_job_col else ""
            if any(k in jb for k in ["CHECKER", "LEADER", "SPV", "SUPERVISOR"]):
                all_checkers_pool[nm.lower()] = f"{nm} ({jb})" if jb else nm
            elif any(k in jb for k in ["ZONE", "PICKER", "PACKER"]):
                all_pickers_pool[nm.lower()] = nm

    if not df_pencapaian.empty:
        pc_nama_col = _find_col(df_pencapaian, ["nama", "nik"], df_pencapaian.columns[1] if len(df_pencapaian.columns) > 1 else df_pencapaian.columns[0])
        for raw_nm in df_pencapaian[pc_nama_col].dropna().astype(str):
            nm = norm_person_name(raw_nm)
            if nm and not nm.isdigit() and nm.lower() != "nan":
                all_pickers_pool.setdefault(nm.lower(), nm)

    # Tambahkan semua picker yang pernah tercatat di sheet ERROR PICKING ke pool
    for nm in df["Picker_Clean"].unique():
        if nm and nm != "-":
            all_pickers_pool.setdefault(nm.lower(), nm)

    return {
        "df": df,
        "cols": {"mid": mid_col, "desc": desc_col, "checker": checker_col},
        "pickers_pool": all_pickers_pool,
        "checkers_pool": all_checkers_pool,
    }

def compute_improvement_table(df_all, period_col, current_p, prev_p, label_curr, label_prev):
    sub_prev = df_all[(df_all[period_col] == prev_p) & (df_all["Picker_Clean"] != "")]
    sub_curr = df_all[(df_all[period_col] == current_p) & (df_all["Picker_Clean"] != "")]

    cnt_prev = sub_prev.groupby("Picker_Clean").size().to_dict()
    cnt_curr = sub_curr.groupby("Picker_Clean").size().to_dict()

    rows = []
    for picker_name, prev_val in cnt_prev.items():
        if prev_val <= 0:
            continue
        curr_val = cnt_curr.get(picker_name, 0)
        diff = curr_val - prev_val
        if diff < 0:
            pct = abs(diff) / prev_val * 100.0
            status = "🌟 Zero Error!" if curr_val == 0 else f"📈 Turun {abs(diff)} Kasus"
            rows.append({
                "Picker": picker_name,
                label_prev: f"{prev_val} Kasus",
                label_curr: f"{curr_val} Kasus",
                "Perbaikan": f"{diff} ({pct:.0f}%)",
                "Status": status,
                "_sort_diff": diff,
                "_sort_curr": curr_val,
            })

    if not rows:
        return pd.DataFrame()
    res = pd.DataFrame(rows).sort_values(by=["_sort_diff", "_sort_curr"], ascending=[True, True])
    return res.drop(columns=["_sort_diff", "_sort_curr"])

# =========================================================================
# TAMPILAN UI DASHBOARD ERROR PICKING
# =========================================================================
def render_error_picking_dashboard(df_err_raw, df_identitas, df_pencapaian):
    st.subheader("🎯 Monitoring & Evaluasi Error Picking")

    bundle = prepare_picking_Analytics_data(df_err_raw, df_identitas, df_pencapaian)
    if not bundle:
        st.warning("Tab 'ERROR PICKING' masih kosong atau format tanggal belum terbaca.")
        return

    df_all = bundle["df"]
    pickers_pool = bundle["pickers_pool"]
    checkers_pool = bundle["checkers_pool"]

    avail_years = sorted(df_all["Year_Str"].unique().tolist(), reverse=True)
    max_dt = df_all["Date_Only"].max()
    default_start = max_dt.replace(day=1)

    c1, c2, c3, c4 = st.columns([0.9, 1.15, 1.15, 1.1])
    with c1:
        yr_sel = st.selectbox("🗓️ Tahun:", avail_years + ["Semua"], index=0, key="ep_yr")
    df_yr = df_all[df_all["Year_Str"] == yr_sel].copy() if yr_sel != "Semua" else df_all.copy()
    yr_max_dt = df_yr["Date_Only"].max() if not df_yr.empty else max_dt
    yr_min_default = yr_max_dt.replace(day=1)

    with c2:
        d_start = st.date_input("Dari Tanggal:", value=yr_min_default, format="DD/MM/YYYY", key=f"ep_ds_{yr_sel}")
    with c3:
        d_end = st.date_input("Sampai Tanggal:", value=yr_max_dt, format="DD/MM/YYYY", key=f"ep_de_{yr_sel}")
    with c4:
        granularity = st.selectbox("📊 Tren Waktu:", ["Harian", "Mingguan", "Bulanan"], index=0, key="ep_gran")

    df_f = df_yr[(df_yr["Date_Only"] >= d_start) & (df_yr["Date_Only"] <= d_end)].copy()
    if df_f.empty:
        st.info("Tidak ada catatan Error Picking pada rentang tanggal tersebut.")
        return

    total_kasus = len(df_f)
    total_qty = df_f["Qty_Abs"].sum()
    picker_terlibat = df_f[df_f["Picker_Clean"] != ""]["Picker_Clean"].nunique()
    blank_checker_cnt = sum(1 for v in df_f["Checker_Clean"] if v == "" or v == "-")

    # Zero Error Pickers pada periode terpilih
    err_pickers_lower = {p.lower() for p in df_f["Picker_Clean"].unique() if p}
    zero_error_names = sorted([disp for k_low, disp in pickers_pool.items() if k_low not in err_pickers_lower])

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Kesalahan", f"{fmt_num(total_kasus)} Kasus")
    m2.metric("Total Selisih Qty", f"{fmt_num(total_qty)} Box")
    m3.metric("Zero Error Picker", f"{len(zero_error_names)} Orang")
    m4.metric("Checker Tercatat", f"{total_kasus - blank_checker_cnt}/{total_kasus} Baris")

    # 1. GRAFIK TREN HARIAN / MINGGUAN / BULANAN
    st.markdown("---")
    if granularity == "Harian":
        st.markdown("**📈 Tren Error Picking Hari ke Hari (Periode Terpilih)**")
        grp_t = df_f.groupby("Date_Only", as_index=False).agg(Kasus=("Picker_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Date_Only")
        items_t = [{
            "label": r["Date_Only"].strftime("%d/%m"),
            "value": float(r["Kasus"]),
            "header": fmt_num(r["Kasus"]),
            "tooltip": f"{r['Date_Only'].strftime('%d/%m/%Y')}: {r['Kasus']} Kasus ({fmt_num(r['Qty'])} Box)"
        } for _, r in grp_t.iterrows()]
        render_picking_3d_bars(items_t, color_hex="#dc2626", chart_id="ep_day")
    elif granularity == "Mingguan":
        st.markdown("**📈 Tren Error Picking Minggu ke Minggu (Tahun Terpilih)**")
        grp_t = df_yr.groupby("Week_Start", as_index=False).agg(Kasus=("Picker_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Week_Start")
        items_t = [{
            "label": f"Mgg {r['Week_Start'].strftime('%d/%m')}",
            "value": float(r["Kasus"]),
            "header": fmt_num(r["Kasus"]),
            "tooltip": f"Minggu mulai {r['Week_Start'].strftime('%d/%m/%Y')}: {r['Kasus']} Kasus ({fmt_num(r['Qty'])} Box)"
        } for _, r in grp_t.iterrows()]
        render_picking_3d_bars(items_t, color_hex="#2563eb", chart_id="ep_week")
    else:
        st.markdown("**📈 Tren Error Picking Bulan ke Bulan (Tahun Terpilih)**")
        grp_t = df_yr.groupby("Month_Period", as_index=False).agg(Kasus=("Picker_Clean", "count"), Qty=("Qty_Abs", "sum")).sort_values("Month_Period")
        items_t = [{
            "label": f"{MONTH_NAMES_ID.get(r['Month_Period'].month, '')[:3]} {r['Month_Period'].year}",
            "value": float(r["Kasus"]),
            "header": fmt_num(r["Kasus"]),
            "tooltip": f"{MONTH_NAMES_ID.get(r['Month_Period'].month, '')} {r['Month_Period'].year}: {r['Kasus']} Kasus ({fmt_num(r['Qty'])} Box)"
        } for _, r in grp_t.iterrows()]
        render_picking_3d_bars(items_t, color_hex="#7c3aed", chart_id="ep_month")

    # 2. TABS ANALISA TIM: TOP 10 SALAH, MOST IMPROVED, ZERO ERROR, & PENGAWAS
    t_top, t_imp, t_zero, t_spv = st.tabs([
        "⚠️ Top 10 Error & Zona",
        "🌟 Paling Improve",
        "🏆 Zero Error (0 Salah)",
        "🕵️ Keaktifan Pengawas"
    ])

    with t_top:
        df_valid_p = df_f[df_f["Picker_Clean"] != ""]
        if not df_valid_p.empty:
            st.markdown("**🔟 Top 10 Picker Paling Sering Salah Picking (Periode Terpilih)**")
            top10 = df_valid_p.groupby("Picker_Clean", as_index=False).agg(
                Total_Kasus=("Error_Clean", "count"),
                Selisih_Box=("Qty_Abs", "sum"),
                Jenis_Dominan=("Error_Clean", lambda s: s.value_counts().index[0] if not s.empty else "-"),
                Zona_Utama=("Zona_Clean", lambda s: s.value_counts().index[0] if not s.empty else "-")
            ).sort_values(by=["Total_Kasus", "Selisih_Box"], ascending=[False, False]).head(10)

            items_p = [{
                "label": r["Picker_Clean"][:16],
                "value": float(r["Total_Kasus"]),
                "header": fmt_num(r["Total_Kasus"]),
                "color": "#e11d48"
            } for _, r in top10.iterrows()]
            render_picking_3d_bars(items_p, color_hex="#e11d48", chart_id="ep_top10")

            top10["Selisih_Box"] = top10["Selisih_Box"].apply(lambda x: f"{fmt_num(x)} Box")
            top10.columns = ["Nama Picker", "Frekuensi Salah", "Total Selisih Qty", "Tipe Dominan", "Zona Dominan"]
            st.dataframe(top10, hide_index=True, use_container_width=True)

        c_et, c_zn = st.columns(2)
        with c_et:
            st.markdown("**📌 Rincian Jenis Kesalahan**")
            grp_et = df_f.groupby("Error_Clean", as_index=False).agg(Kasus=("Picker_Clean", "count"), Box=("Qty_Abs", "sum")).sort_values("Kasus", ascending=False)
            grp_et["Box"] = grp_et["Box"].apply(fmt_num)
            st.dataframe(grp_et, hide_index=True, use_container_width=True)
        with c_zn:
            st.markdown("**📍 Top Zona Rawan Error**")
            grp_zn = df_f[df_f["Zona_Clean"] != "-"].groupby("Zona_Clean", as_index=False).agg(Kasus=("Picker_Clean", "count"), Box=("Qty_Abs", "sum")).sort_values("Kasus", ascending=False).head(8)
            grp_zn["Box"] = grp_zn["Box"].apply(fmt_num)
            st.dataframe(grp_zn, hide_index=True, use_container_width=True)

    with t_imp:
        st.markdown("**🌟 Picker yang Membaik (Penurunan Error Minggu Ini & Bulan Ini)**")
        weeks_sorted = sorted(df_all["Week_Start"].unique().tolist())
        if len(weeks_sorted) >= 2:
            w_curr, w_prev = weeks_sorted[-1], weeks_sorted[-2]
            st.caption(f"Perbandingan Mingguan: **Minggu {w_prev.strftime('%d/%m')}** vs **Minggu {w_curr.strftime('%d/%m/%Y')}**")
            df_imp_w = compute_improvement_table(df_all, "Week_Start", w_curr, w_prev, "Minggu Ini", "Minggu Lalu")
            if not df_imp_w.empty:
                st.dataframe(df_imp_w, hide_index=True, use_container_width=True)
            else:
                st.info("Belum ada penurunan kasus pada perbandingan 2 minggu terakhir.")
        else:
            st.info("Data baru mencakup 1 minggu aktif, perbandingan mingguan akan muncul otomatis saat minggu berikutnya terisi.")

        st.markdown("---")
        months_sorted = sorted(df_all["Month_Period"].unique().tolist())
        if len(months_sorted) >= 2:
            m_curr, m_prev = months_sorted[-1], months_sorted[-2]
            lbl_mc = f"{MONTH_NAMES_ID.get(m_curr.month, '')} {m_curr.year}"
            lbl_mp = f"{MONTH_NAMES_ID.get(m_prev.month, '')} {m_prev.year}"
            st.caption(f"Perbandingan Bulanan: **{lbl_mp}** vs **{lbl_mc}**")
            df_imp_m = compute_improvement_table(df_all, "Month_Period", m_curr, m_prev, lbl_mc, lbl_mp)
            if not df_imp_m.empty:
                st.dataframe(df_imp_m, hide_index=True, use_container_width=True)
            else:
                st.info("Belum ada penurunan kasus pada perbandingan 2 bulan terakhir.")
        else:
            st.info("Data baru mencakup 1 bulan aktif.")

    with t_zero:
        st.markdown(f"**🏆 Karyawan Operasional Tanpa Salah Picking ({len(zero_error_names)} Orang di Periode Ini)**")
        st.caption("Disandingkan dari daftar personel zona/picker di tab `IDENTITAS` & `PENCAPAIAN` yang mencatat 0 kesalahan pada rentang tanggal terpilih.")
        if zero_error_names:
            df_zero = pd.DataFrame({"No": range(1, len(zero_error_names) + 1), "Nama Karyawan": zero_error_names, "Catatan Error": ["✅ 0 Kesalahan"] * len(zero_error_names)})
            st.dataframe(df_zero, hide_index=True, use_container_width=True)
        else:
            st.info("Tidak ditemukan daftar pembanding di tab IDENTITAS / PENCAPAIAN.")

    with t_spv:
        df_chk_filled = df_f[~df_f["Checker_Clean"].isin(["", "-"])]
        c_s1, c_s2 = st.columns(2)
        with c_s1:
            st.markdown("**✅ Pengawas / Checker Aktif Mencatat**")
            if not df_chk_filled.empty:
                grp_chk = df_chk_filled.groupby("Checker_Clean", as_index=False).agg(Temuan_Dicatat=("Picker_Clean", "count")).sort_values("Temuan_Dicatat", ascending=False)
                grp_chk.columns = ["Nama Checker / Pengawas", "Jumlah Catatan"]
                st.dataframe(grp_chk, hide_index=True, use_container_width=True)
            else:
                st.warning("Kolom `CHECKER` pada periode ini masih kosong semua di Google Sheet.")

        with c_s2:
            st.markdown("**⏳ Pengawas Belum / Tidak Aktif Mencatat**")
            active_chk_lower = {c.lower() for c in df_chk_filled["Checker_Clean"].unique()}
            inactive_checkers = sorted([disp for k_low, disp in checkers_pool.items() if k_low not in active_chk_lower])
            if inactive_checkers:
                st.dataframe(pd.DataFrame({"Pengawas / Checker (0 Catatan)": inactive_checkers}), hide_index=True, use_container_width=True)
            else:
                st.success("Seluruh pengawas terdaftar sudah aktif mencatat.")

# =========================================================================
# KONTEKS PINTAR UNTUK CHATBOT AI (ERROR PICKING + ULANG TAHUN IDENTITAS)
# =========================================================================
def get_identitas_birthday_and_self_context(df_identitas, query_str, user_nik, user_nama):
    if df_identitas.empty:
        return ""
    q_low = query_str.lower()
    parts = []

    df_id = df_identitas.copy()
    # Bersihkan kolom nomor dokumen sensitif kecuali diminta khusus
    if not any(k in q_low for k in ["ktp", "bpjs"]):
        drop_c = [c for c in df_id.columns if any(p in c.lower() for p in ["ktp", "bpjs"])]
        if drop_c:
            df_id = df_id.drop(columns=drop_c)

    nik_col = _find_col(df_id, ["nik"], df_id.columns[0])
    nama_col = _find_col(df_id, ["nama"], df_id.columns[1] if len(df_id.columns) > 1 else df_id.columns[0])
    dob_col = _find_col(df_id, ["tanggal lahir", "tgl lahir", "lahir"])

    df_id[nik_col] = df_id[nik_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()

    # 1. Jika pengguna menyebut kata ganti diri sendiri ("saya", "aku", "gue")
    if any(re.search(rf'\b{w}\b', q_low) for w in ["saya", "aku", "gue", "pribadi"]):
        me_df = df_id[df_id[nik_col] == str(user_nik).strip()]
        if not me_df.empty:
            parts.append(f"\n--- DATA PROFIL PENGGUNA YANG SEDANG LOGIN ({user_nama} / NIK {user_nik}) ---\n" + df_to_md(me_df))

    # 2. Jika pengguna menanyakan Ulang Tahun / Kelahiran berdasarkan bulan atau hari ini
    if dob_col and any(k in q_low for k in ["ulang tahun", "ultah", "lahir", "kelahiran", "birthday"]):
        wib_now = datetime.now(timezone(timedelta(hours=7))).date()
        parsed_dob = parse_mixed_dates(df_id[dob_col])
        df_id["_dob_dt"] = parsed_dob
        valid_dob = df_id[df_id["_dob_dt"].notna()].copy()

        target_month = None
        target_day = None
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
    bundle = prepare_picking_Analytics_data(df_err_raw, df_identitas, df_pencapaian)
    if not bundle:
        return "\n--- DATA ERROR PICKING: Tab kosong atau tidak ditemukan ---\n"

    df_all = bundle["df"]
    pickers_pool = bundle["pickers_pool"]
    checkers_pool = bundle["checkers_pool"]

    lines = [
        "\n--- ANALISA LENGKAP DATA ERROR PICKING DC MARUNDA ---",
        f"Total Keseluruhan Catatan: {len(df_all)} Kasus | Total Selisih Qty: {fmt_num(df_all['Qty_Abs'].sum())} Box | Rentang Data: {df_all['Date_Only'].min().strftime('%d/%m/%Y')} s/d {df_all['Date_Only'].max().strftime('%d/%m/%Y')}"
    ]

    # Rekap Bulanan
    grp_m = df_all.groupby("Month_Period", as_index=False).agg(Total_Kasus=("Picker_Clean", "count"), Total_Selisih_Box=("Qty_Abs", "sum")).sort_values("Month_Period")
    grp_m["Bulan"] = grp_m["Month_Period"].apply(lambda p: f"{MONTH_NAMES_ID.get(p.month, '')} {p.year}")
    grp_m["Total_Selisih_Box"] = grp_m["Total_Selisih_Box"].apply(lambda x: f"{fmt_num(x)} Box")
    lines.append("\n[TREN ERROR PICKING PER BULAN]:\n" + df_to_md(grp_m[["Bulan", "Total_Kasus", "Total_Selisih_Box"]]))

    # Rekap Mingguan (6 Minggu Terakhir)
    grp_w = df_all.groupby("Week_Start", as_index=False).agg(Total_Kasus=("Picker_Clean", "count"), Total_Selisih_Box=("Qty_Abs", "sum")).sort_values("Week_Start").tail(6)
    grp_w["Minggu_Mulai"] = grp_w["Week_Start"].apply(lambda d: d.strftime("%d/%m/%Y"))
    grp_w["Total_Selisih_Box"] = grp_w["Total_Selisih_Box"].apply(lambda x: f"{fmt_num(x)} Box")
    lines.append("\n[TREN ERROR PICKING MINGGUAN]:\n" + df_to_md(grp_w[["Minggu_Mulai", "Total_Kasus", "Total_Selisih_Box"]]))

    # Top 10 Sering Salah Picking
    df_vp = df_all[df_all["Picker_Clean"] != ""]
    if not df_vp.empty:
        top10 = df_vp.groupby("Picker_Clean", as_index=False).agg(
            Kasus=("Error_Clean", "count"),
            Selisih_Box=("Qty_Abs", "sum"),
            Tipe_Dominan=("Error_Clean", lambda s: s.value_counts().index[0]),
            Zona=("Zona_Clean", lambda s: s.value_counts().index[0])
        ).sort_values(["Kasus", "Selisih_Box"], ascending=[False, False]).head(10)
        top10["Selisih_Box"] = top10["Selisih_Box"].apply(lambda x: f"{fmt_num(x)} Box")
        lines.append("\n[TOP 10 PICKER PALING SERING SALAH PICKING]:\n" + df_to_md(top10))

    # Most Improved Mingguan & Bulanan
    weeks_s = sorted(df_all["Week_Start"].unique().tolist())
    if len(weeks_s) >= 2:
        imp_w = compute_improvement_table(df_all, "Week_Start", weeks_s[-1], weeks_s[-2], "Minggu_Ini", "Minggu_Lalu")
        if not imp_w.empty:
            lines.append(f"\n[PICKER PALING IMPROVE MINGGU INI ({weeks_s[-1].strftime('%d/%m/%Y')})]:\n" + df_to_md(imp_w.head(10)))

    months_s = sorted(df_all["Month_Period"].unique().tolist())
    if len(months_s) >= 2:
        imp_m = compute_improvement_table(df_all, "Month_Period", months_s[-1], months_s[-2], "Bulan_Ini", "Bulan_Lalu")
        if not imp_m.empty:
            lines.append("\n[PICKER PALING IMPROVE BULAN INI]:\n" + df_to_md(imp_m.head(10)))

    # Zero Error Pickers
    err_low = {p.lower() for p in df_vp["Picker_Clean"].unique()}
    zero_list = sorted([disp for kl, disp in pickers_pool.items() if kl not in err_low])
    if zero_list:
        lines.append(f"\n[KARYAWAN ZERO ERROR / TIDAK PERNAH SALAH PICKING ({len(zero_list)} ORANG)]:\n" + ", ".join(zero_list[:35]))

    # Pengawas / Checker Aktif vs Tidak Aktif
    df_chk = df_all[~df_all["Checker_Clean"].isin(["", "-"])]
    if not df_chk.empty:
        grp_c = df_chk.groupby("Checker_Clean", as_index=False).agg(Temuan=("Picker_Clean", "count")).sort_values("Temuan", ascending=False)
        lines.append("\n[PENGAWAS / CHECKER AKTIF MENCATAT KESALAHAN]:\n" + df_to_md(grp_c))
    else:
        lines.append("\n[STATUS KOLOM CHECKER]: Kolom CHECKER di sheet ERROR PICKING saat ini masih kosong/belum diisi nama pengawas.")

    act_c_low = {c.lower() for c in df_chk["Checker_Clean"].unique()}
    inact_c = sorted([disp for kl, disp in checkers_pool.items() if kl not in act_c_low])
    if inact_c:
        lines.append(f"\n[DAFTAR PENGAWAS/CHECKER DENGAN 0 CATATAN ({len(inact_c)} ORANG)]:\n" + ", ".join(inact_c[:25]))

    return "\n".join(lines)
