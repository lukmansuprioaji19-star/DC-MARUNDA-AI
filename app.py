import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from groq import Groq
import requests
import json
import math
import re
import html
from urllib.parse import quote
from datetime import datetime, timezone, timedelta

# 1. Konfigurasi Halaman & Icon Aplikasi
st.set_page_config(
    page_title="DC Marunda AI",
    page_icon="logo.png",
    layout="centered"
)

# 2. Inject HTML untuk Branding PWA
st.markdown(
    "<head><title>DC Marunda AI</title><meta name='apple-mobile-web-app-title' content='DC Marunda AI'><meta name='application-name' content='DC Marunda AI'><link rel='icon' type='image/png' href='logo.png'><link rel='apple-touch-icon' href='logo.png'><link rel='shortcut icon' href='logo.png'></head>",
    unsafe_allow_html=True
)

# 3. Header Tampilan Aplikasi dengan Logo
col1, col2 = st.columns([1, 5])
with col1:
    st.image("logo.png", width=65)
with col2:
    st.title("DC Marunda AI")

# 4. Ambil Secrets dari Streamlit
raw_keys = [
    st.secrets.get("GROQ_API_KEY", ""),
    st.secrets.get("GROQ_API_KEY_1", ""),
    st.secrets.get("GROQ_API_KEY_2", ""),
    st.secrets.get("GROQ_API_KEY_3", ""),
]
ACTIVE_KEYS = list(dict.fromkeys([k for k in raw_keys if k]))
LOG_WEBHOOK_URL = st.secrets.get("LOG_WEBHOOK_URL", "")

# 5. ID Google Sheet Operasional DC Marunda
SHEET_ID = "1pCLPIS2Gi55_hQPTAp8v753TeU6WWPbchAAKGPDg6wE"

MONTH_MAP_ID = {
    "januari": 1, "jan": 1, "january": 1,
    "februari": 2, "feb": 2, "february": 2,
    "maret": 3, "mar": 3, "march": 3,
    "april": 4, "apr": 4,
    "mei": 5, "may": 5,
    "juni": 6, "jun": 6, "june": 6,
    "juli": 7, "jul": 7, "july": 7,
    "agustus": 8, "agu": 8, "ags": 8, "aug": 8, "august": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10, "oct": 10, "october": 10,
    "november": 11, "nov": 11,
    "desember": 12, "des": 12, "dec": 12, "december": 12,
}

@st.cache_data(ttl=15)
def load_sheet_df(sheet_id, tab_name):
    encoded_tab = quote(str(tab_name).strip())
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={encoded_tab}"
    try:
        df = pd.read_csv(url, dtype=str)
        df = df.dropna(how="all")
        df.columns = [str(col).strip() for col in df.columns]
        return df
    except Exception:
        return pd.DataFrame()

def df_to_clean_table(df):
    if df.empty:
        return ""
    header = "| " + " | ".join(df.columns) + " |"
    separator = "| " + " | ".join(["---"] * len(df.columns)) + " |"
    rows = []
    for _, row in df.fillna("-").iterrows():
        rows.append("| " + " | ".join(str(val).replace("\n", " ") for val in row.values) + " |")
    return "\n".join([header, separator] + rows)

def load_sheet_tab(sheet_id, tab_name):
    df = load_sheet_df(sheet_id, tab_name)
    if not df.empty:
        return f"\n--- DATA TAB: {tab_name} ---\n" + df_to_clean_table(df)
    return ""

def validate_and_get_user(sheet_id, nik_input):
    if not nik_input or not str(nik_input).strip():
        return False, None
    
    clean_nik = str(nik_input).strip()
    df_identitas = load_sheet_df(sheet_id, "IDENTITAS")
    if df_identitas.empty:
        df_identitas = load_sheet_df(sheet_id, "INDENTITAS")
    
    if not df_identitas.empty:
        nik_col = next((c for c in df_identitas.columns if "nik" in c.lower()), df_identitas.columns[0])
        nama_col = next((c for c in df_identitas.columns if "nama" in c.lower()), df_identitas.columns[1] if len(df_identitas.columns) > 1 else df_identitas.columns[0])
        
        df_identitas[nik_col] = df_identitas[nik_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
        match = df_identitas[df_identitas[nik_col] == clean_nik]
        if not match.empty:
            return True, str(match.iloc[0][nama_col]).strip()
            
    return False, None

def clean_rupiah_series(series):
    cleaned = series.fillna("0").astype(str).str.replace(r'[^0-9]', '', regex=True)
    return pd.to_numeric(cleaned, errors='coerce').fillna(0).abs()

def clean_decimal_series(series):
    def parse_val(val):
        s = str(val).strip()
        if not s or s.lower() in ["nan", "none", "-"]:
            return 0.0
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        try:
            return abs(float(s))
        except ValueError:
            return 0.0
    return series.apply(parse_val)

def format_rupiah(val):
    return f"Rp {int(round(val)):,}".replace(",", ".")

def format_box(val):
    if abs(val - round(val)) < 1e-6:
        return f"{int(round(val)):,}".replace(",", ".")
    return f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def format_header_number(val, compact=False):
    if not compact:
        return format_box(val)
    if val >= 100:
        return f"{int(round(val)):,}".replace(",", ".")
    elif val >= 10:
        s = f"{val:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return s[:-2] if s.endswith(",0") else s
    return format_box(val)

def month_sort_key(bulan_val):
    s = str(bulan_val).strip().lower()
    yr_match = re.search(r'(20\d{2})', s)
    yr = int(yr_match.group(1)) if yr_match else 9999
    m_num = 99
    for token in re.split(r'[\s\-/]+', s):
        if token in MONTH_MAP_ID:
            m_num = MONTH_MAP_ID[token]
            break
    return (yr, m_num, s)

def extract_row_years(df_target, parsed_dates):
    years = []
    bulan_series = df_target["Bulan"] if "Bulan" in df_target.columns else pd.Series([""] * len(df_target), index=df_target.index)
    for idx in df_target.index:
        dt_val = parsed_dates.loc[idx] if idx in parsed_dates.index else None
        if pd.notna(dt_val) and hasattr(dt_val, "year"):
            years.append(str(dt_val.year))
        else:
            b_str = str(bulan_series.loc[idx])
            m = re.search(r'(20\d{2})', b_str)
            years.append(m.group(1) if m else "")
    return pd.Series(years, index=df_target.index)

def get_box_col_name(df):
    return next((c for c in df.columns if "total box" in c.lower()), "Qty" if "Qty" in df.columns else None)

# =========================================================================
# ENGINE VISUALISASI GRAFIK 3D INTERAKTIF (TANPA LIBRARY TAMBAHAN)
# =========================================================================
def adjust_hex_color(hex_str, factor):
    h = str(hex_str).lstrip("#")
    if len(h) != 6:
        return "#38bdf8"
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if factor > 1.0:
        t = min(1.0, factor - 1.0)
        r = int(r + (255 - r) * t)
        g = int(g + (255 - g) * t)
        b = int(b + (255 - b) * t)
    else:
        r = int(r * factor)
        g = int(g * factor)
        b = int(b * factor)
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"

def nice_axis_max(max_val):
    if max_val <= 0:
        return 10.0
    mag = 10 ** math.floor(math.log10(max_val))
    norm = max_val / mag
    for step in [1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0]:
        if step >= norm * 1.08:
            return step * mag
    return 12.0 * mag

def render_3d_bar_chart(items, unit_label="Box", chart_id="bar3d"):
    if not items:
        return
    n = len(items)
    compact_mode = n > 10

    if n <= 6:
        slot_w, bar_w, dx, dy = 96, 44, 14, 10
        lbl_angle = 0
        val_font = 12
    elif n <= 14:
        slot_w, bar_w, dx, dy = 54, 26, 10, 8
        lbl_angle = -30
        val_font = 11
    else:
        slot_w, bar_w, dx, dy = 31, 17, 7, 6
        lbl_angle = -45
        val_font = 10

    left_pad = 66
    right_pad = 34
    top_pad = 64
    plot_h = 225
    bottom_pad = 92

    plot_w = max(460, n * slot_w + 20)
    svg_w = left_pad + plot_w + right_pad
    base_y = top_pad + plot_h
    svg_h = base_y + bottom_pad
    min_css_w = min(svg_w, 660) if n > 10 else 320

    max_raw = max((it["value"] for it in items), default=1.0)
    y_max = nice_axis_max(max_raw)

    defs_list = []
    grid_list = []
    bars_list = []

    # Dinding Belakang & Lantai Panggung 3D
    wall_back = (
        f'<polygon points="{left_pad + dx},{top_pad - dy} {left_pad + plot_w + dx},{top_pad - dy} '
        f'{left_pad + plot_w + dx},{base_y - dy} {left_pad + dx},{base_y - dy}" '
        f'fill="rgba(30,41,59,0.28)" />'
    )
    wall_left = (
        f'<polygon points="{left_pad},{top_pad} {left_pad + dx},{top_pad - dy} '
        f'{left_pad + dx},{base_y - dy} {left_pad},{base_y}" '
        f'fill="rgba(15,23,42,0.45)" />'
    )
    floor_3d = (
        f'<polygon points="{left_pad},{base_y} {left_pad + dx},{base_y - dy} '
        f'{left_pad + plot_w + dx},{base_y - dy} {left_pad + plot_w},{base_y}" '
        f'fill="rgba(51,65,85,0.45)" stroke="rgba(148,163,184,0.25)" stroke-width="1" />'
    )

    # Garis Grid Sumbu Y 3D
    for i in range(5):
        ratio = i / 4.0
        g_val = y_max * ratio
        gy = base_y - (plot_h * ratio)
        lbl_y = format_header_number(g_val, compact=True)
        grid_list.append(
            f'<polyline points="{left_pad},{gy:.1f} {left_pad + dx},{gy - dy:.1f} {left_pad + plot_w + dx},{gy - dy:.1f}" '
            f'fill="none" stroke="rgba(148,163,184,0.16)" stroke-width="1" />'
            f'<text x="{left_pad - 8}" y="{gy + 4:.1f}" text-anchor="end" fill="#94a3b8" font-size="10.5" font-family="sans-serif">{html.escape(lbl_y)}</text>'
        )

    # Gambar Balok 3D + Angka Header Data
    start_x = left_pad + (plot_w - n * slot_w) / 2.0
    for idx, it in enumerate(items):
        val = float(it["value"])
        h = max(3.0, (val / y_max) * plot_h) if val > 0 else 0.0
        x = start_x + idx * slot_w + (slot_w - bar_w) / 2.0
        y = base_y - h

        base_col = it.get("color", "#38bdf8")
        top_col = adjust_hex_color(base_col, 1.35)
        bot_col = adjust_hex_color(base_col, 0.80)
        side_col = adjust_hex_color(base_col, 0.58)
        grad_id = f"grad_{chart_id}_{idx}"

        defs_list.append(
            f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{base_col}" />'
            f'<stop offset="100%" stop-color="{bot_col}" />'
            f'</linearGradient>'
        )

        safe_label = html.escape(str(it["label"]), quote=True)
        safe_disp = html.escape(str(it["header_text"]), quote=True)
        safe_tip = html.escape(str(it["tooltip"]), quote=True)

        front_rect = f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="url(#{grad_id})" />'
        top_face = (
            f'<polygon points="{x:.1f},{y:.1f} {x + dx:.1f},{y - dy:.1f} '
            f'{x + bar_w + dx:.1f},{y - dy:.1f} {x + bar_w:.1f},{y:.1f}" fill="{top_col}" />'
        )
        side_face = (
            f'<polygon points="{x + bar_w:.1f},{y:.1f} {x + bar_w + dx:.1f},{y - dy:.1f} '
            f'{x + bar_w + dx:.1f},{base_y - dy:.1f} {x + bar_w:.1f},{base_y:.1f}" fill="{side_col}" />'
        )

        # Posisi Angka Header di Atas Atap 3D
        hx = x + (bar_w / 2.0) + (dx * 0.55)
        hy = y - dy - 6.0
        if lbl_angle == 0:
            header_svg = (
                f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="middle" fill="#f8fafc" '
                f'font-size="{val_font}" font-weight="700" font-family="sans-serif" '
                f'style="paint-order:stroke;stroke:#0e1117;stroke-width:3px;stroke-linejoin:round;">{safe_disp}</text>'
            )
        else:
            header_svg = (
                f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="start" fill="#f8fafc" '
                f'font-size="{val_font}" font-weight="700" font-family="sans-serif" '
                f'transform="rotate({lbl_angle} {hx:.1f} {hy:.1f})" '
                f'style="paint-order:stroke;stroke:#0e1117;stroke-width:3px;stroke-linejoin:round;">{safe_disp}</text>'
            )

        # Label Kategori Sumbu X
        lx = x + bar_w / 2.0
        ly = base_y + 14
        if n <= 6:
            x_lbl_svg = (
                f'<text x="{lx:.1f}" y="{ly + 6:.1f}" text-anchor="middle" fill="#e2e8f0" '
                f'font-size="11.5" font-weight="600" font-family="sans-serif">{safe_label}</text>'
            )
        else:
            x_lbl_svg = (
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" fill="#cbd5e1" '
                f'font-size="10.5" font-family="sans-serif" transform="rotate(-55 {lx:.1f} {ly:.1f})">{safe_label}</text>'
            )

        bars_list.append(
            f'<g class="bar3d-item" data-tip="{safe_tip}">'
            f'{side_face}{front_rect}{top_face}{header_svg}'
            f'</g>{x_lbl_svg}'
        )

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      body {{
        margin: 0; padding: 0; background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        overflow-y: hidden;
      }}
      .wrap3d {{
        width: 100%; overflow-x: auto; padding-bottom: 4px;
        background: linear-gradient(180deg, rgba(30,41,59,0.35) 0%, rgba(15,23,42,0.55) 100%);
        border: 1px solid rgba(148,163,184,0.18); border-radius: 12px;
      }}
      .bar3d-item {{
        cursor: pointer; transition: transform 0.18s ease, filter 0.18s ease;
      }}
      .bar3d-item:hover {{
        transform: translateY(-4px); filter: brightness(1.16);
      }}
      .tip3d {{
        position: fixed; display: none; pointer-events: none; z-index: 9999;
        background: rgba(15, 23, 42, 0.96); color: #f8fafc;
        border: 1px solid rgba(56, 189, 248, 0.5); border-radius: 8px;
        padding: 8px 11px; font-size: 12px; line-height: 1.45;
        box-shadow: 0 8px 20px rgba(0,0,0,0.45); white-space: nowrap;
      }}
    </style>
    </head>
    <body>
      <div class="wrap3d">
        <svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%; min-width:{min_css_w}px; height:auto; display:block;">
          <defs>{"".join(defs_list)}</defs>
          {wall_back}
          {wall_left}
          {"".join(grid_list)}
          {floor_3d}
          {"".join(bars_list)}
        </svg>
      </div>
      <div id="tip" class="tip3d"></div>
      <script>
        const tip = document.getElementById('tip');
        document.querySelectorAll('.bar3d-item').forEach(el => {{
          el.addEventListener('mousemove', e => {{
            tip.innerHTML = el.getAttribute('data-tip');
            tip.style.display = 'block';
            const pad = 10;
            const r = tip.getBoundingClientRect();
            let left = e.clientX + 14;
            let top = e.clientY - 12;
            if (left + r.width > window.innerWidth - pad) left = e.clientX - r.width - 14;
            if (top + r.height > window.innerHeight - pad) top = window.innerHeight - r.height - pad;
            if (top < pad) top = pad;
            if (left < pad) left = pad;
            tip.style.left = left + 'px';
            tip.style.top = top + 'px';
          }});
          el.addEventListener('mouseleave', () => {{ tip.style.display = 'none'; }});
        }});
      </script>
    </body>
    </html>
    """
    components.html(html_code, height=415)

def render_3d_pie_chart(slices_data):
    if not slices_data:
        return

    total_val = sum(float(s["value"]) for s in slices_data)
    if total_val <= 0:
        return

    cx, cy = 220.0, 122.0
    rx, ry = 152.0, 82.0
    depth = 26.0
    svg_w, svg_h = 440, 268

    walls_svg = []
    tops_svg = []
    labels_svg = []
    legend_items_html = []

    cur_angle = 1.5 * math.pi  # Mulai dari arah jam 12 searah jarum jam
    single_slice = len(slices_data) == 1

    for idx, s in enumerate(slices_data):
        val = float(s["value"])
        pct = (val / total_val) * 100.0
        span = (val / total_val) * 2.0 * math.pi
        t1 = cur_angle % (2.0 * math.pi)
        t2 = t1 + span
        cur_angle = t1 + span

        col = s["color"]
        side_col = adjust_hex_color(col, 0.58)
        top_hi = adjust_hex_color(col, 1.18)
        grad_id = f"pgrad_{idx}"

        safe_name = html.escape(str(s["label"]), quote=True)
        safe_rp = html.escape(str(s["rp_text"]), quote=True)
        safe_tip = html.escape(str(s["tooltip"]), quote=True)

        # 1. Dinding Samping Silinder 3D (Bagian Depan Sudut 0 s/d Pi)
        if single_slice:
            vis_arcs = [(0.0, math.pi)]
        else:
            vis_arcs = []
            for offset in (0.0, 2.0 * math.pi):
                a_start = max(t1, offset) - offset
                a_end = min(t2, offset + math.pi) - offset
                if a_end - a_start > 1e-4:
                    vis_arcs.append((a_start, a_end))

        for a1, a2 in vis_arcs:
            x1, y1 = cx + rx * math.cos(a1), cy + ry * math.sin(a1)
            x2, y2 = cx + rx * math.cos(a2), cy + ry * math.sin(a2)
            wall_d = (
                f"M {x1:.2f} {y1:.2f} "
                f"A {rx:.2f} {ry:.2f} 0 0 1 {x2:.2f} {y2:.2f} "
                f"L {x2:.2f} {y2 + depth:.2f} "
                f"A {rx:.2f} {ry:.2f} 0 0 0 {x1:.2f} {y1 + depth:.2f} Z"
            )
            walls_svg.append(f'<path d="{wall_d}" fill="{side_col}" class="pie-part-{idx}" data-tip="{safe_tip}" />')

        # 2. Permukaan Atas Irisan 3D Pie
        defs_grad = (
            f'<radialGradient id="{grad_id}" cx="38%" cy="35%" r="70%">'
            f'<stop offset="0%" stop-color="{top_hi}" />'
            f'<stop offset="100%" stop-color="{col}" />'
            f'</radialGradient>'
        )
        if single_slice or span >= 2.0 * math.pi - 1e-4:
            tops_svg.append(
                f'<defs>{defs_grad}</defs>'
                f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="url(#{grad_id})" '
                f'stroke="#0f172a" stroke-width="1.2" class="pie-slice pie-part-{idx}" data-tip="{safe_tip}" />'
            )
        else:
            x1, y1 = cx + rx * math.cos(t1), cy + ry * math.sin(t1)
            x2, y2 = cx + rx * math.cos(t2), cy + ry * math.sin(t2)
            large_arc = 1 if span > math.pi else 0
            wedge_d = (
                f"M {cx:.2f} {cy:.2f} L {x1:.2f} {y1:.2f} "
                f"A {rx:.2f} {ry:.2f} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z"
            )
            tops_svg.append(
                f'<defs>{defs_grad}</defs>'
                f'<path d="{wedge_d}" fill="url(#{grad_id})" stroke="#0f172a" stroke-width="1.3" '
                f'class="pie-slice pie-part-{idx}" data-tip="{safe_tip}" />'
            )

        # 3. Label Persentase di Atas Irisan (>= 4.5%)
        if pct >= 4.5:
            mid_a = t1 + span / 2.0
            lx = cx + rx * 0.64 * math.cos(mid_a)
            ly = cy + ry * 0.64 * math.sin(mid_a) + 4.0
            labels_svg.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" fill="#ffffff" '
                f'font-size="11.5" font-weight="700" font-family="sans-serif" pointer-events="none" '
                f'style="paint-order:stroke;stroke:rgba(15,23,42,0.9);stroke-width:3.2px;stroke-linejoin:round;">'
                f'{pct:.1f}%</text>'
            )

        # 4. Kartu Legenda Interaktif Top 10 + Others
        legend_items_html.append(
            f'<div class="leg-item" data-idx="{idx}" data-tip="{safe_tip}">'
            f'  <span class="leg-dot" style="background:{col};"></span>'
            f'  <span class="leg-name">{safe_name}</span>'
            f'  <span class="leg-val">{safe_rp} <b>({pct:.1f}%)</b></span>'
            f'</div>'
        )

    row_count = (len(slices_data) + 1) // 2
    iframe_h = 285 + row_count * 34

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      body {{
        margin: 0; padding: 0; background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        color: #f8fafc; overflow: hidden;
      }}
      .card3d {{
        background: linear-gradient(180deg, rgba(30,41,59,0.35) 0%, rgba(15,23,42,0.58) 100%);
        border: 1px solid rgba(148,163,184,0.18); border-radius: 12px;
        padding: 10px 14px 14px 14px;
      }}
      .pie-slice {{
        cursor: pointer; transition: filter 0.18s ease;
      }}
      .pie-slice:hover, .active-slice {{
        filter: brightness(1.22) drop-shadow(0 0 6px rgba(255,255,255,0.35));
      }}
      .leg-grid {{
        display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 6px 12px; margin-top: 4px;
      }}
      @media (max-width: 520px) {{
        .leg-grid {{ grid-template-columns: 1fr; }}
      }}
      .leg-item {{
        display: flex; align-items: center; gap: 7px;
        background: rgba(15,23,42,0.55); border: 1px solid rgba(148,163,184,0.14);
        border-radius: 7px; padding: 5px 8px; font-size: 11.5px; cursor: pointer;
        transition: background 0.15s ease, border-color 0.15s ease;
      }}
      .leg-item:hover {{
        background: rgba(51,65,85,0.65); border-color: rgba(56,189,248,0.45);
      }}
      .leg-dot {{
        width: 10px; height: 10px; border-radius: 3px; flex-shrink: 0;
      }}
      .leg-name {{
        color: #e2e8f0; font-weight: 600; white-space: nowrap;
        overflow: hidden; text-overflow: ellipsis; flex: 1;
      }}
      .leg-val {{
        color: #94a3b8; font-size: 11px; white-space: nowrap;
      }}
      .leg-val b {{ color: #38bdf8; }}
      .tip3d {{
        position: fixed; display: none; pointer-events: none; z-index: 9999;
        background: rgba(15, 23, 42, 0.96); color: #f8fafc;
        border: 1px solid rgba(56, 189, 248, 0.5); border-radius: 8px;
        padding: 8px 11px; font-size: 12px; line-height: 1.45;
        box-shadow: 0 8px 20px rgba(0,0,0,0.5); white-space: nowrap;
      }}
    </style>
    </head>
    <body>
      <div class="card3d">
        <svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%; max-width:440px; height:auto; display:block; margin:0 auto;">
          <ellipse cx="{cx}" cy="{cy + depth + 10}" rx="{rx * 0.94}" ry="{ry * 0.88}" fill="rgba(0,0,0,0.38)" />
          {"".join(walls_svg)}
          {"".join(tops_svg)}
          {"".join(labels_svg)}
        </svg>
        <div class="leg-grid">
          {"".join(legend_items_html)}
        </div>
      </div>
      <div id="tip" class="tip3d"></div>
      <script>
        const tip = document.getElementById('tip');
        function showTip(e, htmlTxt) {{
          tip.innerHTML = htmlTxt;
          tip.style.display = 'block';
          const pad = 10;
          const r = tip.getBoundingClientRect();
          let left = e.clientX + 14;
          let top = e.clientY - 12;
          if (left + r.width > window.innerWidth - pad) left = e.clientX - r.width - 14;
          if (top + r.height > window.innerHeight - pad) top = window.innerHeight - r.height - pad;
          if (top < pad) top = pad;
          if (left < pad) left = pad;
          tip.style.left = left + 'px';
          tip.style.top = top + 'px';
        }}
        document.querySelectorAll('[data-tip]').forEach(el => {{
          el.addEventListener('mousemove', e => showTip(e, el.getAttribute('data-tip')));
          el.addEventListener('mouseleave', () => {{ tip.style.display = 'none'; }});
        }});
        document.querySelectorAll('.leg-item').forEach(item => {{
          const idx = item.getAttribute('data-idx');
          item.addEventListener('mouseenter', () => {{
            document.querySelectorAll('.pie-part-' + idx).forEach(p => p.classList.add('active-slice'));
          }});
          item.addEventListener('mouseleave', () => {{
            document.querySelectorAll('.pie-part-' + idx).forEach(p => p.classList.remove('active-slice'));
          }});
        }});
      </script>
    </body>
    </html>
    """
    components.html(html_code, height=max(460, iframe_h))

def build_wa_recap(tgl_obj, zona_str, pic_nama, pic_nik, df_zone, reasons_dict, box_col, reason_map):
    if df_zone.empty:
        return ""
    df_tmp = df_zone.copy()
    df_tmp["Box_Num"] = clean_decimal_series(df_tmp[box_col]) if box_col and box_col in df_tmp.columns else 0.0
    df_tmp["Harga_Num"] = clean_rupiah_series(df_tmp["Harga"]) if "Harga" in df_tmp.columns else 0
    df_tmp["Code_Sel"] = df_tmp["Baris_Sheet"].apply(lambda b: reasons_dict.get(int(b), ""))

    tot_sku = len(df_tmp)
    tot_box = df_tmp["Box_Num"].sum()
    tot_rp = df_tmp["Harga_Num"].sum()
    terisi = sum(1 for c in df_tmp["Code_Sel"] if c != "")

    tgl_label = tgl_obj.strftime("%d/%m/%Y") if tgl_obj else "-"
    lines = [
        "*⚠️ LAPORAN WAREHOUSE DAMAGE - DC MARUNDA*",
        f"📅 Tanggal : {tgl_label}",
        f"📍 Zona    : {zona_str or '-'}",
        f"👤 PIC     : {pic_nama} (NIK: {pic_nik})",
        "────────────────────",
        f"📦 *Total Damage* : {format_box(tot_box)} Box ({tot_sku} Item)",
        f"💰 *Total Nilai*  : {format_rupiah(tot_rp)}",
        f"✅ *Status Input* : {terisi}/{tot_sku} Terisi",
        "────────────────────",
        "*RINCIAN SUMBER BS (5 KODE WARNA):*"
    ]

    color_meta = [
        ("INB", "🔴 Inbound "),
        ("HAN", "🔵 Handling"),
        ("OUT", "🟡 Outbound"),
        ("HAM", "🟢 Hama    "),
        ("SKR", "⚪ SKR     "),
    ]
    for code, label in color_meta:
        sub = df_tmp[df_tmp["Code_Sel"] == code]
        b_sum = sub["Box_Num"].sum()
        r_sum = sub["Harga_Num"].sum()
        if len(sub) > 0:
            lines.append(f"{label} : {format_box(b_sum)} Box ({format_rupiah(r_sum)})")

    belum = df_tmp[df_tmp["Code_Sel"] == ""]
    if len(belum) > 0:
        lines.append(f"⏳ Belum Isi: {len(belum)} Item ({format_box(belum['Box_Num'].sum())} Box)")

    if tot_rp > 0:
        top_item = df_tmp.sort_values(by="Harga_Num", ascending=False).iloc[0]
        top_desc = str(top_item.get("Desc", top_item.get("MID", "-"))).strip()
        lines.append("────────────────────")
        lines.append(f"🔥 *Nilai Tertinggi:* [{top_item.get('MID', '-')}] {top_desc} ({format_rupiah(top_item['Harga_Num'])})")

    lines.append("_Generated by DC Marunda AI_")
    return "\n".join(lines)

def on_card_pill_change(f_key, row_b_num, w_key, l2c):
    picked_val = st.session_state.get(w_key)
    st.session_state[f_key][row_b_num] = l2c.get(picked_val, "") if picked_val else ""

def get_damage_analytics_context(sheet_id):
    df = load_sheet_df(sheet_id, "Warehouse Damage")
    if df.empty:
        return "\n--- DATA WAREHOUSE DAMAGE: Kosong atau tidak ditemukan ---\n"
    
    df_calc = df.copy()
    box_col = get_box_col_name(df_calc)
    df_calc["Box_Num"] = clean_decimal_series(df_calc[box_col]) if box_col else 0.0
    df_calc["Harga_Num"] = clean_rupiah_series(df_calc["Harga"]) if "Harga" in df_calc.columns else 0
    
    summary_parts = ["\n--- ANALISA & REKAPITULASI DATA WAREHOUSE DAMAGE (SATUAN: TOTAL BOX) ---"]
    summary_parts.append(
        f"Total Keseluruhan Item: {len(df_calc)} baris | "
        f"Total Damage: {format_box(df_calc['Box_Num'].sum())} Box | "
        f"Total Nilai Rupiah: {format_rupiah(df_calc['Harga_Num'].sum())}"
    )
    
    if "Bulan" in df_calc.columns:
        monthly_rows = []
        grouped_bln = sorted(df_calc.groupby("Bulan", dropna=False), key=lambda x: month_sort_key(x[0]))
        for bln, grp in grouped_bln:
            tot_b = grp["Box_Num"].sum()
            tot_v = grp["Harga_Num"].sum()
            top_m_txt, top_b_txt = "-", "-"
            if "Brand" in grp.columns:
                grp_brand = grp[grp["Brand"].notna() & (grp["Brand"].astype(str).str.strip() != "")].groupby("Brand", as_index=False).agg(Box=("Box_Num", "sum"), Nilai=("Harga_Num", "sum"))
                if not grp_brand.empty:
                    tv = grp_brand.sort_values(by="Nilai", ascending=False).iloc[0]
                    tb = grp_brand.sort_values(by="Box", ascending=False).iloc[0]
                    top_m_txt = f"{tv['Brand']} ({format_rupiah(tv['Nilai'])})"
                    top_b_txt = f"{tb['Brand']} ({format_box(tb['Box'])} Box)"
            monthly_rows.append({
                "Bulan": str(bln),
                "Total_Box_Bulan": f"{format_box(tot_b)} Box",
                "Total_Value_Bulan": format_rupiah(tot_v),
                "Brand_Termahal": top_m_txt,
                "Brand_Terbanyak_Box": top_b_txt
            })
        if monthly_rows:
            summary_parts.append("\n[REKAP TOTAL VALUE BULANAN & BRAND TERTINGGI]:\n" + df_to_clean_table(pd.DataFrame(monthly_rows)))
        
    if "Brand" in df_calc.columns:
        rekap_brand = df_calc.groupby("Brand", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_brand = rekap_brand.sort_values(by="Total_Nilai", ascending=False)
        rekap_brand["Total_Box"] = rekap_brand["Total_Box"].apply(format_box) + " Box"
        rekap_brand["Total_Nilai"] = rekap_brand["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP TOP 15 BRAND (URUT NILAI TERTINGGI)]:\n" + df_to_clean_table(rekap_brand.head(15)))
        
    if "Zona" in df_calc.columns:
        rekap_zona = df_calc.groupby("Zona", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_zona = rekap_zona.sort_values(by="Total_Box", ascending=False)
        rekap_zona["Total_Box"] = rekap_zona["Total_Box"].apply(format_box) + " Box"
        rekap_zona["Total_Nilai"] = rekap_zona["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER ZONA]:\n" + df_to_clean_table(rekap_zona))
        
    if "Reason" in df_calc.columns:
        df_calc["Reason_Clean"] = df_calc["Reason"].fillna("Belum Diisi").replace("", "Belum Diisi")
        rekap_reason = df_calc.groupby("Reason_Clean").agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_reason["Total_Box"] = rekap_reason["Total_Box"].apply(format_box) + " Box"
        rekap_reason["Total_Nilai"] = rekap_reason["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER REASON]:\n" + df_to_clean_table(rekap_reason))

    summary_parts.append("\n[DETAIL DATA WAREHOUSE DAMAGE (30 BARIS TERAKHIR)]:\n" + df_to_clean_table(df.tail(30)))
    return "\n".join(summary_parts)

def search_identitas_data(sheet_id, query):
    df = load_sheet_df(sheet_id, "IDENTITAS")
    if df.empty:
        df = load_sheet_df(sheet_id, "INDENTITAS")
    if df.empty:
        return "\n--- DATA TAB IDENTITAS TIDAK TERSEDIA ---\n"
    
    words = [w.strip() for w in query.lower().split() if len(w.strip()) > 0]
    ignore_words = {"siapa", "saja", "yang", "masuk", "jam", "pukul", "hari", "ini", "besok", "di", "mana", "berapa", "tolong", "cek", "ada", "apa", "mau", "tanya", "soal", "info", "data"}
    clean_words = [w for w in words if w not in ignore_words]
    
    search_series = df.fillna("").astype(str).apply(lambda row: " ".join(row.values), axis=1).str.lower()
    
    time_query = None
    for w in words:
        if ":" in w:
            time_query = w
            break
        elif w.isdigit() and len(w) <= 2:
            time_query = f"{w}:00"
            break

    filtered_df = pd.DataFrame()
    if time_query:
        jadwal_cols = [c for c in df.columns if "jadwal" in c.lower() or "masuk" in c.lower()]
        if jadwal_cols:
            cond = pd.Series(False, index=df.index)
            for jc in jadwal_cols:
                cond = cond | df[jc].astype(str).str.contains(time_query, regex=False, na=False)
            filtered_df = df[cond]

    if filtered_df.empty and clean_words:
        cond = pd.Series(False, index=df.index)
        for w in clean_words:
            if len(w) > 1:
                cond = cond | search_series.str.contains(w, regex=False, na=False)
        filtered_df = df[cond]

    if not filtered_df.empty:
        return f"\n--- DATA IDENTITAS & JADWAL KARYAWAN (DITEMUKAN {len(filtered_df)} ORANG RELEVAN) ---\n" + df_to_clean_table(filtered_df.head(25))
    
    return "\n--- DATA TABEL IDENTITAS: TIDAK DITEMUKAN ---\n"

def search_mid_data(sheet_id, query):
    df_mid = load_sheet_df(sheet_id, "MID")
    if df_mid.empty:
        return "\n--- DATA TAB: MID kosong atau tidak ditemukan ---\n"
    
    words = [w.strip() for w in query.lower().split() if len(w.strip()) > 0]
    filtered_df = pd.DataFrame()
    
    mid_col = next((c for c in df_mid.columns if "mid" in c.lower()), df_mid.columns[0])
    desc_col = next((c for c in df_mid.columns if "desc" in c.lower()), df_mid.columns[1] if len(df_mid.columns)>1 else df_mid.columns[0])
    mg2_col = next((c for c in df_mid.columns if "mg2" in c.lower() or "mg" in c.lower()), df_mid.columns[2] if len(df_mid.columns)>2 else None)
    
    df_mid[mid_col] = df_mid[mid_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
    
    if any(k in query.lower() for k in ["mg2", "satu mg", "sama dengan"]):
        target_mg2 = None
        if mg2_col:
            for word in words:
                exact_mid_match = df_mid[df_mid[mid_col] == word]
                if not exact_mid_match.empty:
                    target_mg2 = exact_mid_match.iloc[0][mg2_col]
                    break
        if target_mg2 and mg2_col:
            filtered_df = df_mid[df_mid[mg2_col].astype(str).str.strip().str.lower() == str(target_mg2).strip().lower()]

    if filtered_df.empty:
        for word in words:
            if word.isdigit() and len(word) >= 4:
                exact_mid = df_mid[df_mid[mid_col] == word]
                if not exact_mid.empty:
                    filtered_df = exact_mid
                    break

    if filtered_df.empty:
        search_series = df_mid[mid_col].fillna("").astype(str) + " " + df_mid[desc_col].fillna("").astype(str)
        if mg2_col:
            search_series += " " + df_mid[mg2_col].fillna("").astype(str)
        search_series = search_series.str.lower()
        
        ignore_words = {"ada", "berapa", "varian", "yang", "ukurannya", "ukuran", "saja", "apa", "sama", "dengan", "ok", "kalau", "saya", "mau", "cari", "tanya", "soal", "mid", "barang", "produk", "info"}
        clean_words = [w for w in words if w not in ignore_words and len(w) > 0]
        
        if clean_words:
            condition = pd.Series(True, index=df_mid.index)
            for word in clean_words:
                condition = condition & search_series.str.contains(word, regex=False, na=False)
            filtered_df = df_mid[condition]
            
            if filtered_df.empty:
                loose_condition = pd.Series(False, index=df_mid.index)
                for word in clean_words:
                    if len(word) > 2:
                        loose_condition = loose_condition | search_series.str.contains(word, regex=False, na=False)
                filtered_df = df_mid[loose_condition]

    if not filtered_df.empty:
        return f"\n--- DATA TAB MID (HASIL PENCARIAN RELEVAN) ---\n" + df_to_clean_table(filtered_df.head(30))
    
    return "\n--- DATA TAB MID: TIDAK DITEMUKAN BARANG YANG COCOK DENGAN PENCARIAN INI ---\n"

def get_user_insentif_data(sheet_id, user_nik, query):
    df_insentif = load_sheet_df(sheet_id, "INSENTIF")
    if df_insentif.empty:
        return "\n--- STATUS KEAMANAN INSENTIF: Tab INSENTIF tidak tersedia ---\n"
    
    nik_col = next((c for c in df_insentif.columns if "nik" in c.lower()), df_insentif.columns[0])
    key_col = next((c for c in df_insentif.columns if "kunci" in c.lower() or "pass" in c.lower() or "sandi" in c.lower()), None)
    
    df_insentif[nik_col] = df_insentif[nik_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
    clean_login_nik = str(user_nik).strip()
    
    for word in query.split():
        clean_w = word.strip().replace(".", "").replace(",", "")
        if clean_w.isdigit() and len(clean_w) >= 6 and clean_w != clean_login_nik:
            return "\n--- STATUS KEAMANAN INSENTIF: DITOLAK! Anda tidak diizinkan mengecek atau menanyakan data/kata kunci milik NIK lain. Hanya boleh mengecek NIK Anda sendiri yang sedang login. ---\n"
            
    user_data = df_insentif[df_insentif[nik_col] == clean_login_nik]
    if user_data.empty:
        return f"\n--- STATUS KEAMANAN INSENTIF: Data insentif tidak ditemukan untuk NIK login Anda ({clean_login_nik}) ---\n"
        
    if key_col:
        valid_keyword = str(user_data.iloc[0][key_col]).strip().lower()
        if not valid_keyword or valid_keyword == "nan":
            return "\n--- STATUS KEAMANAN INSENTIF: Kata kunci Anda belum diatur di sheet INSENTIF. Hubungi Admin. ---\n"
            
        if valid_keyword in query.lower():
            safe_data = user_data.drop(columns=[key_col])
            return f"\n--- STATUS KEAMANAN INSENTIF: TERVERIFIKASI (KATA KUNCI COCOK UNTUK NIK {clean_login_nik}) ---\n" + df_to_clean_table(safe_data)
        else:
            return "\n--- STATUS KEAMANAN INSENTIF: TERKUNCI! Pengguna BELUM menyebutkan Kata Kunci yang benar. Wajib minta pengguna menyebutkan Kata Kunci pribadinya terlebih dahulu sebelum menampilkan nominal/poin insentif. Jangan pernah membocorkan kata kunci siapapun! ---\n"
            
    return "\n--- STATUS KEAMANAN INSENTIF: Kolom Kata Kunci tidak ditemukan di sheet INSENTIF ---\n"

def log_chat_to_sheet(nik, nama, pertanyaan, jawaban_ai):
    if not LOG_WEBHOOK_URL:
        return
    try:
        wib = timezone(timedelta(hours=7))
        waktu_sekarang = datetime.now(wib).strftime("%Y-%m-%d %H:%M:%S")
        payload = {
            "action": "log_chat",
            "waktu": waktu_sekarang,
            "nik": str(nik).strip(),
            "nama": str(nama).strip(),
            "pertanyaan": str(pertanyaan).strip(),
            "jawaban_ai": str(jawaban_ai).strip()
        }
        requests.post(LOG_WEBHOOK_URL.strip(), data=payload, timeout=5)
    except Exception:
        pass

def get_context_by_category(sheet_id, query, user_nik):
    q = query.lower()
    
    df_ins = load_sheet_df(sheet_id, "INSENTIF")
    user_has_keyword_in_query = False
    if not df_ins.empty:
        nik_c = next((c for c in df_ins.columns if "nik" in c.lower()), df_ins.columns[0])
        key_c = next((c for c in df_ins.columns if "kunci" in c.lower() or "pass" in c.lower() or "sandi" in c.lower()), None)
        if key_c:
            df_ins[nik_c] = df_ins[nik_c].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
            u_row = df_ins[df_ins[nik_c] == str(user_nik).strip()]
            if not u_row.empty:
                kw = str(u_row.iloc[0][key_c]).strip().lower()
                if kw and kw != "nan" and kw in q:
                    user_has_keyword_in_query = True

    if user_has_keyword_in_query or any(k in q for k in ["insentif", "poin", "point", "kata kunci", "bonus"]):
        return get_user_insentif_data(sheet_id, user_nik, query)

    damage_keywords = ["damage", "rusak", "bad stock", "bad-stock", "bs", "reason", "hama", "skr", "handling", "brand", "termahal", "terbanyak"]
    if any(k in q for k in damage_keywords):
        return get_damage_analytics_context(sheet_id)
        
    mid_keywords = ["mid", "barang", "produk", "desc", "mg2", "pcs in box", "pcs inbox", "sebox", "shelf life", "expired", "ed", "75%", "varian", "ukuran"]
    if any(k in q for k in mid_keywords):
        return search_mid_data(sheet_id, query)
        
    elif any(k in q for k in ["kpi", "whu", "ofr"]):
        return load_sheet_tab(sheet_id, "KPI")
    elif any(k in q for k in ["pencapaian", "box", "pcs", "lead time"]):
        return load_sheet_tab(sheet_id, "PENCAPAIAN")
    elif any(k in q for k in ["tcode", "t-code", "code", "sap", "spkb", "wavepick", "running"]):
        return load_sheet_tab(sheet_id, "T-CODE")
        
    identitas_keywords = ["jadwal", "shift", "masuk jam", "jam berapa", "libur", "inbound", "outbound", "checker", "leader", "spv", "kepala gudang", "no hp", "nomor hp", "alamat", "email", "tanggal lahir", "tempat lahir", "karyawan", "zone", "bpjs", "ktp"]
    if any(k in q for k in identitas_keywords):
        return search_identitas_data(sheet_id, query)

    ident_res = search_identitas_data(sheet_id, query)
    if "DITEMUKAN" in ident_res:
        return ident_res
    return search_mid_data(sheet_id, query)

# 6. Sidebar Input NIK & Validasi Ketat
st.sidebar.header("🔐 Access Control")
user_nik = st.sidebar.text_input("Masukkan NIK Anda Sendiri:", value="", placeholder="Contoh: 5104001")
st.sidebar.caption("⚠️ *Wajib menggunakan NIK pribadi Anda. Dilarang menggunakan NIK orang lain.*")

is_valid_user = False
user_nama = None

if user_nik:
    is_valid_user, user_nama = validate_and_get_user(SHEET_ID, user_nik)
    if is_valid_user:
        st.sidebar.success(f"👤 **{user_nama}**\nNIK: `{user_nik}`")
    else:
        st.sidebar.error("❌ NIK Tidak Terdaftar di Data Karyawan!")
else:
    st.sidebar.info("Masukkan NIK resmi Anda di tab **IDENTITAS** untuk membuka akses.")

# 7. PILIHAN MODE UTAMA
if is_valid_user:
    st.markdown("---")
    mode_pilihan = st.radio(
        "Pilih Menu Layanan:",
        ["📦 Tanya Operasional", "💬 Obrolan di Luar Operasional", "⚠️ Laporan Warehouse Damage"],
        horizontal=True
    )
    st.markdown("---")

    # =========================================================================
    # MODE 3: LAPORAN WAREHOUSE DAMAGE (KARTU HP + 3D ANALYTICS + FILTER TAHUN)
    # =========================================================================
    if mode_pilihan == "⚠️ Laporan Warehouse Damage":
        col_title, col_ref = st.columns([4, 1])
        with col_title:
            st.subheader("⚠️ Warehouse Damage")
        with col_ref:
            if st.button("🔄 Refresh"):
                st.cache_data.clear()
                for k in list(st.session_state.keys()):
                    if k.startswith("dmg_") or k.startswith("ver_dmg_") or k.startswith("pg_dmg_"):
                        del st.session_state[k]
                st.rerun()

        df_damage = load_sheet_df(SHEET_ID, "Warehouse Damage")
        
        if df_damage.empty:
            st.warning("Tab 'Warehouse Damage' masih kosong.")
        else:
            is_pengawas_9 = str(user_nik).strip().startswith("9")
            wib_now = datetime.now(timezone(timedelta(hours=7))).date()

            def parse_sheet_dates(df_target):
                if "Tanggal" not in df_target.columns:
                    return pd.Series(pd.NaT, index=df_target.index)
                tgl_str_clean = df_target["Tanggal"].fillna("").astype(str).str.strip().str.replace(".", "/", regex=False)
                return pd.to_datetime(tgl_str_clean, dayfirst=True, errors="coerce").dt.date

            def render_grafik_damage(df_src):
                df_all = df_src.copy()
                df_all["Parsed_Date"] = parse_sheet_dates(df_all)
                df_all["Year_Str"] = extract_row_years(df_all, df_all["Parsed_Date"])

                avail_years = sorted([y for y in df_all["Year_Str"].unique().tolist() if y != ""], reverse=True)
                year_options = avail_years + ["Semua Tahun"] if avail_years else ["Semua Tahun"]

                st.markdown("##### 📅 Filter Tahun & Rentang Tanggal Analisa")
                c_yr, c_tgl1, c_tgl2 = st.columns([1, 1.2, 1.2])
                with c_yr:
                    pilih_tahun = st.selectbox("🗓️ Tahun:", year_options, index=0, key="analisa_pilih_tahun")

                if pilih_tahun != "Semua Tahun":
                    df_yr_scope = df_all[df_all["Year_Str"] == pilih_tahun].copy()
                else:
                    df_yr_scope = df_all.copy()

                valid_dates = df_yr_scope["Parsed_Date"].dropna()
                min_dt = valid_dates.min() if not valid_dates.empty else wib_now
                max_dt = valid_dates.max() if not valid_dates.empty else wib_now

                with c_tgl1:
                    tgl_awal = st.date_input("Dari Tanggal:", value=min_dt, format="DD/MM/YYYY", key=f"analisa_tgl_awal_{pilih_tahun}")
                with c_tgl2:
                    tgl_akhir = st.date_input("Sampai Tanggal:", value=max_dt, format="DD/MM/YYYY", key=f"analisa_tgl_akhir_{pilih_tahun}")

                df_chart = df_yr_scope.copy()
                if tgl_awal and tgl_akhir and not valid_dates.empty:
                    cond_dt = (df_chart["Parsed_Date"] >= tgl_awal) & (df_chart["Parsed_Date"] <= tgl_akhir)
                    # Tetap sertakan baris di tahun terpilih jika kolom Tanggal kosong tapi Bulan punya tahun tersebut
                    cond_no_dt = df_chart["Parsed_Date"].isna() & (pilih_tahun != "Semua Tahun")
                    df_chart = df_chart[cond_dt | cond_no_dt]

                if df_chart.empty:
                    st.info("Tidak ada data damage pada filter Tahun & Rentang Tanggal yang dipilih.")
                    return

                box_col = get_box_col_name(df_chart)
                df_chart["Box_Num"] = clean_decimal_series(df_chart[box_col]) if box_col else 0.0
                df_chart["Harga_Num"] = clean_rupiah_series(df_chart["Harga"]) if "Harga" in df_chart.columns else 0

                tot_box_all = df_chart["Box_Num"].sum()
                tot_hrg_all = df_chart["Harga_Num"].sum()
                UNFILLED_TOKENS = {"", "belum diisi", "none", "nan", "-", "null"}
                reason_raw = df_chart["Reason"].fillna("").astype(str).str.strip() if "Reason" in df_chart.columns else pd.Series([""] * len(df_chart), index=df_chart.index)
                belum_isi_cnt = sum(1 for v in reason_raw if v.lower() in UNFILLED_TOKENS)

                m1, m2, m3 = st.columns(3)
                m1.metric("Total Damage (Box)", f"{format_box(tot_box_all)} Box")
                m2.metric("Total Nilai Damage", format_rupiah(tot_hrg_all))
                m3.metric("Status Reason", f"{len(df_chart) - belum_isi_cnt}/{len(df_chart)} Selesai")

                # Tombol Export CSV untuk Excel
                df_export = df_chart.drop(columns=["Parsed_Date", "Year_Str", "Box_Num", "Harga_Num"], errors="ignore")
                csv_bytes = df_export.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="📥 Download Laporan Terfilter (.CSV / Excel)",
                    data=csv_bytes,
                    file_name=f"Laporan_Warehouse_Damage_{pilih_tahun}_{tgl_awal}_{tgl_akhir}.csv",
                    mime="text/csv",
                    use_container_width=True
                )

                if "Brand" in df_chart.columns:
                    df_b_clean = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    if not df_b_clean.empty:
                        grp_b = df_b_clean.groupby("Brand", as_index=False).agg(Total_Box=("Box_Num", "sum"), Total_Harga=("Harga_Num", "sum"))
                        top_mahal = grp_b.sort_values(by="Total_Harga", ascending=False).iloc[0]
                        top_banyak = grp_b.sort_values(by="Total_Box", ascending=False).iloc[0]

                        h1, h2 = st.columns(2)
                        h1.info(f"💸 **Brand Paling Mahal:**\n**{top_mahal['Brand']}** ({format_rupiah(top_mahal['Total_Harga'])})")
                        h2.warning(f"📦 **Brand Paling Banyak:**\n**{top_banyak['Brand']}** ({format_box(top_banyak['Total_Box'])} Box)")

                st.markdown("---")

                # Top 5 SKU Penyumbang Kerugian Terbesar
                if "MID" in df_chart.columns and tot_hrg_all > 0:
                    st.markdown("**🔥 Top 5 Barang (SKU) Penyumbang Nilai Damage Terbesar**")
                    grp_cols = ["MID", "Desc"] if "Desc" in df_chart.columns else ["MID"]
                    top_sku = df_chart.groupby(grp_cols, as_index=False).agg(
                        Box=("Box_Num", "sum"),
                        Nilai=("Harga_Num", "sum")
                    ).sort_values(by="Nilai", ascending=False).head(5)
                    top_sku["Kontribusi (%)"] = top_sku["Nilai"].apply(lambda x: f"{(x / tot_hrg_all * 100):.1f}%")
                    top_sku["Total Box"] = top_sku["Box"].apply(lambda x: f"{format_box(x)} Box")
                    top_sku["Nilai Rupiah"] = top_sku["Nilai"].apply(format_rupiah)
                    show_sku_cols = grp_cols + ["Total Box", "Nilai Rupiah", "Kontribusi (%)"]
                    st.dataframe(top_sku[show_sku_cols], hide_index=True, use_container_width=True)

                # TABEL REKAP TOTAL VALUE BULANAN & BRAND TERTINGGI (URUT KALENDER + TOTAL TAHUN)
                if "Bulan" in df_chart.columns:
                    st.markdown(f"**🏆 Rekap Total Value Bulanan & Brand Tertinggi ({pilih_tahun})**")
                    monthly_top = []
                    grouped_months = sorted(df_chart.groupby("Bulan", dropna=False), key=lambda x: month_sort_key(x[0]))
                    for bln, grp in grouped_months:
                        tot_bln_box = grp["Box_Num"].sum()
                        tot_bln_hrg = grp["Harga_Num"].sum()
                        t_hrg_str, t_box_str = "-", "-"
                        if "Brand" in grp.columns:
                            grp_b = grp[grp["Brand"].notna() & (grp["Brand"].astype(str).str.strip() != "")].groupby("Brand", as_index=False).agg(Box=("Box_Num", "sum"), Harga=("Harga_Num", "sum"))
                            if not grp_b.empty:
                                t_hrg = grp_b.sort_values(by="Harga", ascending=False).iloc[0]
                                t_box = grp_b.sort_values(by="Box", ascending=False).iloc[0]
                                t_hrg_str = f"{t_hrg['Brand']} ({format_rupiah(t_hrg['Harga'])})"
                                t_box_str = f"{t_box['Brand']} ({format_box(t_box['Box'])} Box)"
                        monthly_top.append({
                            "Bulan": str(bln),
                            "Total Value Bulan (Rp)": format_rupiah(tot_bln_hrg),
                            "Total Box Bulan": f"{format_box(tot_bln_box)} Box",
                            "Brand Termahal (Rp)": t_hrg_str,
                            "Brand Terbanyak (Box)": t_box_str
                        })

                    if monthly_top:
                        # Baris Grand Total di Bawah Tabel
                        overall_m_str, overall_b_str = "-", "-"
                        if "Brand" in df_chart.columns:
                            all_b = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")].groupby("Brand", as_index=False).agg(Box=("Box_Num", "sum"), Harga=("Harga_Num", "sum"))
                            if not all_b.empty:
                                om = all_b.sort_values(by="Harga", ascending=False).iloc[0]
                                ob = all_b.sort_values(by="Box", ascending=False).iloc[0]
                                overall_m_str = f"{om['Brand']} ({format_rupiah(om['Harga'])})"
                                overall_b_str = f"{ob['Brand']} ({format_box(ob['Box'])} Box)"
                        monthly_top.append({
                            "Bulan": f"📌 TOTAL ({pilih_tahun})",
                            "Total Value Bulan (Rp)": format_rupiah(tot_hrg_all),
                            "Total Box Bulan": f"{format_box(tot_box_all)} Box",
                            "Brand Termahal (Rp)": overall_m_str,
                            "Brand Terbanyak (Box)": overall_b_str
                        })
                        st.dataframe(pd.DataFrame(monthly_top), hide_index=True, use_container_width=True)

                st.markdown("---")

                # =================================================================
                # 1. GRAFIK 3D DAMAGE PER REASON (TANPA "BELUM DIISI")
                # =================================================================
                st.markdown("**1. Grafik 3D Damage per Reason (Total Box — Hanya yang Sudah Terisi)**")
                if "Reason" in df_chart.columns:
                    df_chart["Reason_Clean"] = df_chart["Reason"].fillna("").astype(str).str.strip()
                    df_reason_valid = df_chart[~df_chart["Reason_Clean"].str.lower().isin(UNFILLED_TOKENS)].copy()

                    if df_reason_valid.empty:
                        st.info("Belum ada item yang diisi Reason pada periode ini (data 'Belum Diisi' disembunyikan sesuai pengaturan).")
                    else:
                        REASON_COLORS = {
                            "inbound": "#ef4444",
                            "handling": "#3b82f6",
                            "outbound": "#eab308",
                            "hama": "#22c55e",
                            "skr": "#e2e8f0"
                        }
                        grp_r = df_reason_valid.groupby("Reason_Clean", as_index=False).agg(
                            Box=("Box_Num", "sum"),
                            Harga=("Harga_Num", "sum")
                        ).sort_values(by="Box", ascending=False)
                        grp_r = grp_r[grp_r["Box"] > 0]
                        tot_r_box = grp_r["Box"].sum()

                        reason_3d_items = []
                        for _, r_row in grp_r.iterrows():
                            r_name = str(r_row["Reason_Clean"])
                            r_box = float(r_row["Box"])
                            r_hrg = float(r_row["Harga"])
                            r_pct = (r_box / tot_r_box * 100.0) if tot_r_box > 0 else 0.0
                            reason_3d_items.append({
                                "label": r_name,
                                "value": r_box,
                                "header_text": format_header_number(r_box, compact=False),
                                "color": REASON_COLORS.get(r_name.lower(), "#a855f7"),
                                "tooltip": f"<b>{html.escape(r_name)}</b><br>📦 Total: {format_box(r_box)} Box ({r_pct:.1f}%)<br>💰 Nilai: {format_rupiah(r_hrg)}"
                            })
                        render_3d_bar_chart(reason_3d_items, unit_label="Box", chart_id="reason3d")
                        if belum_isi_cnt > 0:
                            st.caption(f"ℹ️ *{belum_isi_cnt:,} baris yang belum diisi Reason disembunyikan otomatis agar perbandingan 5 sumber kerusakan terlihat proporsional.*".replace(",", "."))

                # =================================================================
                # 2. GRAFIK 3D PIE DAMAGE PER BRAND (TOP 10 TERMAHAL + OTHERS)
                # =================================================================
                st.markdown("**2. Grafik 3D Pie Damage per Brand (Top 10 Termahal & Others)**")
                if "Brand" in df_chart.columns:
                    df_brand = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    grp_brand = df_brand.groupby("Brand", as_index=False).agg(
                        Harga=("Harga_Num", "sum"),
                        Box=("Box_Num", "sum")
                    )
                    grp_brand = grp_brand[grp_brand["Harga"] > 0].sort_values(by="Harga", ascending=False).reset_index(drop=True)

                    if grp_brand.empty:
                        st.info("Tidak ada data nilai Brand untuk ditampilkan.")
                    else:
                        PIE_PALETTE = [
                            "#f43f5e", "#3b82f6", "#f59e0b", "#10b981", "#8b5cf6",
                            "#06b6d4", "#ec4899", "#84cc16", "#f97316", "#6366f1"
                        ]
                        top10_b = grp_brand.head(10)
                        rest_b = grp_brand.iloc[10:]
                        tot_b_hrg = grp_brand["Harga"].sum()

                        pie_slices = []
                        for idx_b, b_row in top10_b.iterrows():
                            b_name = str(b_row["Brand"])
                            b_val = float(b_row["Harga"])
                            b_box = float(b_row["Box"])
                            b_pct = (b_val / tot_b_hrg * 100.0) if tot_b_hrg > 0 else 0.0
                            pie_slices.append({
                                "label": f"#{idx_b + 1} {b_name}",
                                "value": b_val,
                                "rp_text": format_rupiah(b_val),
                                "color": PIE_PALETTE[idx_b % len(PIE_PALETTE)],
                                "tooltip": f"<b>#{idx_b + 1} {html.escape(b_name)}</b><br>💰 Nilai: {format_rupiah(b_val)} ({b_pct:.1f}%)<br>📦 Total: {format_box(b_box)} Box"
                            })

                        if not rest_b.empty and rest_b["Harga"].sum() > 0:
                            oth_val = float(rest_b["Harga"].sum())
                            oth_box = float(rest_b["Box"].sum())
                            oth_cnt = len(rest_b)
                            oth_pct = (oth_val / tot_b_hrg * 100.0) if tot_b_hrg > 0 else 0.0
                            pie_slices.append({
                                "label": f"Others ({oth_cnt} Brand)",
                                "value": oth_val,
                                "rp_text": format_rupiah(oth_val),
                                "color": "#64748b",
                                "tooltip": f"<b>Others ({oth_cnt} Brand Lainnya)</b><br>💰 Nilai: {format_rupiah(oth_val)} ({oth_pct:.1f}%)<br>📦 Total: {format_box(oth_box)} Box"
                            })

                        render_3d_pie_chart(pie_slices)

                # =================================================================
                # 3. GRAFIK 3D DAMAGE PER ZONA (DENGAN ANGKA HEADER DATA)
                # =================================================================
                c_ztitle, c_zsort = st.columns([3, 1.3])
                with c_ztitle:
                    st.markdown("**3. Grafik 3D Damage per Zona (Total Box)**")
                with c_zsort:
                    sort_zona_desc = st.toggle("Urut Terbesar", value=False, key="sort_zona_3d")

                if "Zona" in df_chart.columns:
                    df_zona = df_chart[df_chart["Zona"].notna() & (df_chart["Zona"].astype(str).str.strip() != "")]
                    grp_zona = df_zona.groupby("Zona", as_index=False).agg(
                        Box=("Box_Num", "sum"),
                        Harga=("Harga_Num", "sum")
                    )
                    grp_zona = grp_zona[grp_zona["Box"] > 0]
                    if sort_zona_desc:
                        grp_zona = grp_zona.sort_values(by="Box", ascending=False)
                    else:
                        grp_zona = grp_zona.sort_values(by="Zona", ascending=True)

                    if grp_zona.empty:
                        st.info("Tidak ada data Zona untuk ditampilkan.")
                    else:
                        tot_z_box = grp_zona["Box"].sum()
                        is_compact_z = len(grp_zona) > 10
                        zona_3d_items = []
                        for _, z_row in grp_zona.iterrows():
                            z_name = str(z_row["Zona"])
                            z_box = float(z_row["Box"])
                            z_hrg = float(z_row["Harga"])
                            z_pct = (z_box / tot_z_box * 100.0) if tot_z_box > 0 else 0.0
                            zona_3d_items.append({
                                "label": z_name,
                                "value": z_box,
                                "header_text": format_header_number(z_box, compact=is_compact_z),
                                "color": "#38bdf8",
                                "tooltip": f"<b>{html.escape(z_name)}</b><br>📦 Total: {format_box(z_box)} Box ({z_pct:.1f}%)<br>💰 Nilai: {format_rupiah(z_hrg)}"
                            })
                        render_3d_bar_chart(zona_3d_items, unit_label="Box", chart_id="zona3d")

            if is_pengawas_9:
                tab_input, tab_grafik = st.tabs(["📱 Input Cepat (HP)", "📊 Grafik & Analisa Eksekutif"])
                
                with tab_input:
                    df_damage["Baris_Sheet"] = df_damage.index + 2
                    
                    col_f1, col_f2 = st.columns(2)
                    with col_f1:
                        pilih_tgl_cal = st.date_input("📅 Tanggal:", value=wib_now, format="DD/MM/YYYY", key="input_tgl")
                    with col_f2:
                        zona_list = df_damage["Zona"].dropna().astype(str).str.strip().unique().tolist() if "Zona" in df_damage.columns else []
                        list_zona = sorted([z for z in zona_list if z != ""])
                        pilih_zona = st.selectbox("📍 Zona:", list_zona) if list_zona else None
                    
                    df_filtered = df_damage.copy()
                    if pilih_tgl_cal and "Tanggal" in df_filtered.columns:
                        parsed_dates = parse_sheet_dates(df_filtered)
                        df_filtered = df_filtered[parsed_dates == pilih_tgl_cal]
                        
                    if pilih_zona and "Zona" in df_filtered.columns:
                        df_filtered = df_filtered[df_filtered["Zona"].astype(str).str.strip() == pilih_zona]
                    
                    if df_filtered.empty:
                        st.info(f"Tidak ada data damage pada tanggal **{pilih_tgl_cal.strftime('%d/%m/%Y')}** untuk zona tersebut.")
                    else:
                        if "Desc" in df_filtered.columns:
                            df_filtered = df_filtered.sort_values(by="Desc", ascending=True)
                        
                        all_zone_rows = [int(x) for x in df_filtered["Baris_Sheet"].tolist()]
                        box_c = get_box_col_name(df_filtered)
                        
                        filter_key = f"dmg_{pilih_tgl_cal}_{pilih_zona}"
                        ver_key = f"ver_{filter_key}"
                        page_key = f"pg_{filter_key}"
                        
                        REASON_MAP = {
                            "INB": "Inbound",
                            "HAN": "Handling",
                            "OUT": "Outbound",
                            "HAM": "Hama",
                            "SKR": "SKR"
                        }
                        REVERSE_MAP = {v.lower(): k for k, v in REASON_MAP.items()}
                        PILL_OPTIONS = ["🔴 INB", "🔵 HAN", "🟡 OUT", "🟢 HAM", "⚪ SKR"]
                        LABEL_TO_CODE = {
                            "🔴 INB": "INB",
                            "🔵 HAN": "HAN",
                            "🟡 OUT": "OUT",
                            "🟢 HAM": "HAM",
                            "⚪ SKR": "SKR",
                        }
                        CODE_TO_LABEL = {v: k for k, v in LABEL_TO_CODE.items()}
                        CODE_BADGE = {
                            "INB": "🔴 Inbound",
                            "HAN": "🔵 Handling",
                            "OUT": "🟡 Outbound",
                            "HAM": "🟢 Hama",
                            "SKR": "⚪ SKR",
                            "": "⏳ Belum Diisi"
                        }
                        
                        if filter_key not in st.session_state:
                            init_reasons = {}
                            for _, r in df_filtered.iterrows():
                                r_sheet = str(r.get("Reason", "")).strip().lower()
                                init_reasons[int(r["Baris_Sheet"])] = REVERSE_MAP.get(r_sheet, "")
                            st.session_state[filter_key] = init_reasons
                        
                        if ver_key not in st.session_state:
                            st.session_state[ver_key] = 0
                        if page_key not in st.session_state:
                            st.session_state[page_key] = 1
                        
                        current_reasons = st.session_state[filter_key]
                        terisi_count = sum(1 for b in all_zone_rows if current_reasons.get(b, "") != "")
                        prog_ratio = terisi_count / len(all_zone_rows) if all_zone_rows else 0.0
                        
                        st.progress(prog_ratio, text=f"Progress Input Zona: {terisi_count} / {len(all_zone_rows)} Item ({int(prog_ratio * 100)}%)")
                        st.caption("🔴 **INB**: Inbound • 🔵 **HAN**: Handling • 🟡 **OUT**: Outbound • 🟢 **HAM**: Hama • ⚪ **SKR**: SKR")
                        
                        sw1, sw2 = st.columns(2)
                        with sw1:
                            only_unfilled = st.toggle("🔍 Hanya Belum Diisi (Sheet)", value=False, key=f"uf_{filter_key}")
                        with sw2:
                            use_table_mode = st.toggle("📋 Mode Tabel (PC)", value=False, key=f"tm_{filter_key}")
                        
                        if only_unfilled:
                            df_view = df_filtered[df_filtered["Reason"].fillna("").astype(str).str.strip() == ""].copy()
                        else:
                            df_view = df_filtered.copy()
                        
                        if df_view.empty:
                            st.success("🎉 Semua item pada Tanggal & Zona ini sudah terisi di Google Sheet! Matikan saklar 'Hanya Belum Diisi' jika ingin mengubah data.")
                        else:
                            ITEMS_PER_PAGE = 10
                            total_items_view = len(df_view)
                            total_pages = max(1, (total_items_view + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
                            
                            if total_pages > 1:
                                page_labels = [
                                    f"Hal {p} ({(p-1)*ITEMS_PER_PAGE + 1}-{min(p*ITEMS_PER_PAGE, total_items_view)})"
                                    for p in range(1, total_pages + 1)
                                ]
                                cur_pg_idx = min(max(0, st.session_state[page_key] - 1), total_pages - 1)
                                if hasattr(st, "pills"):
                                    picked_pg = st.pills(
                                        "📄 Pilih Kelompok (Per 10 Item):",
                                        options=page_labels,
                                        default=page_labels[cur_pg_idx],
                                        key=f"pg_pill_{filter_key}_{total_pages}"
                                    )
                                    if picked_pg in page_labels:
                                        st.session_state[page_key] = page_labels.index(picked_pg) + 1
                                else:
                                    picked_pg = st.radio(
                                        "📄 Pilih Kelompok (Per 10 Item):",
                                        options=page_labels,
                                        index=cur_pg_idx,
                                        horizontal=True,
                                        key=f"pg_rad_{filter_key}_{total_pages}"
                                    )
                                    st.session_state[page_key] = page_labels.index(picked_pg) + 1
                            else:
                                st.session_state[page_key] = 1
                            
                            active_page = min(max(1, st.session_state[page_key]), total_pages)
                            start_idx = (active_page - 1) * ITEMS_PER_PAGE
                            end_idx = min(start_idx + ITEMS_PER_PAGE, total_items_view)
                            df_page = df_view.iloc[start_idx:end_idx].copy()
                            page_row_mapping = [int(x) for x in df_page["Baris_Sheet"].tolist()]
                            
                            with st.expander(f"⚡ Isi Cepat Sekaligus (Item {start_idx + 1}–{end_idx} di Halaman Ini)"):
                                quick_target = st.radio(
                                    "Target Pengisian Cepat:",
                                    ["Halaman Ini Saja (Maks 10 Item)", "Semua Item di Zona Ini"],
                                    horizontal=True,
                                    key=f"qt_{filter_key}"
                                )
                                target_rows = page_row_mapping if "Halaman Ini" in quick_target else [int(x) for x in df_view["Baris_Sheet"].tolist()]
                                
                                q_choice = st.radio(
                                    "Pilih Warna Sumber BS:",
                                    PILL_OPTIONS,
                                    horizontal=True,
                                    key=f"qc_{filter_key}"
                                )
                                c_q1, c_q2, c_q3 = st.columns(3)
                                with c_q1:
                                    if st.button("✅ Isi yang Kosong", use_container_width=True):
                                        code_to_set = LABEL_TO_CODE[q_choice]
                                        for b_num in target_rows:
                                            if st.session_state[filter_key].get(b_num, "") == "":
                                                st.session_state[filter_key][b_num] = code_to_set
                                        st.session_state[ver_key] += 1
                                        st.rerun()
                                with c_q2:
                                    if st.button("🔄 Timpa Semua", use_container_width=True):
                                        code_to_set = LABEL_TO_CODE[q_choice]
                                        for b_num in target_rows:
                                            st.session_state[filter_key][b_num] = code_to_set
                                        st.session_state[ver_key] += 1
                                        st.rerun()
                                with c_q3:
                                    if st.button("⏬ Tarik ke Bawah", use_container_width=True):
                                        last_c = ""
                                        for b_num in target_rows:
                                            cur_c = st.session_state[filter_key].get(b_num, "")
                                            if cur_c:
                                                last_c = cur_c
                                            elif last_c:
                                                st.session_state[filter_key][b_num] = last_c
                                        st.session_state[ver_key] += 1
                                        st.rerun()

                            if not use_table_mode:
                                for offset, (_, r) in enumerate(df_page.iterrows(), start=start_idx + 1):
                                    b_num = int(r["Baris_Sheet"])
                                    cur_code = st.session_state[filter_key].get(b_num, "")
                                    default_lbl = CODE_TO_LABEL.get(cur_code, None)
                                    box_val = format_box(clean_decimal_series(pd.Series([r[box_c]])).iloc[0]) if box_c and box_c in r else "-"
                                    desc_txt = str(r.get("Desc", "-")).strip()
                                    mid_txt = str(r.get("MID", "-")).strip()
                                    qty_txt = f"{r.get('Qty', '-')} {r.get('Uom', '')}".strip()
                                    hrg_txt = str(r.get("Harga", "-")).strip()
                                    
                                    with st.container(border=True):
                                        st.markdown(f"**#{offset} • `{mid_txt}`** — {desc_txt}")
                                        st.caption(f"📦 {qty_txt} (**{box_val} Box**) • 💰 {hrg_txt} • Status: **{CODE_BADGE.get(cur_code, '⏳ Belum Diisi')}**")
                                        
                                        w_key = f"card_{filter_key}_{b_num}_{st.session_state[ver_key]}"
                                        if hasattr(st, "pills"):
                                            st.pills(
                                                "Sumber BS",
                                                options=PILL_OPTIONS,
                                                default=default_lbl,
                                                key=w_key,
                                                on_change=on_card_pill_change,
                                                args=(filter_key, b_num, w_key, LABEL_TO_CODE),
                                                label_visibility="collapsed"
                                            )
                                        else:
                                            rad_opts = ["➖"] + PILL_OPTIONS
                                            idx_d = rad_opts.index(default_lbl) if default_lbl in rad_opts else 0
                                            st.radio(
                                                "Sumber BS",
                                                options=rad_opts,
                                                index=idx_d,
                                                horizontal=True,
                                                key=w_key,
                                                on_change=on_card_pill_change,
                                                args=(filter_key, b_num, w_key, LABEL_TO_CODE),
                                                label_visibility="collapsed"
                                            )
                            else:
                                rows_display = []
                                for _, r in df_page.iterrows():
                                    b_num = int(r["Baris_Sheet"])
                                    sel = st.session_state[filter_key].get(b_num, "")
                                    box_val = format_box(clean_decimal_series(pd.Series([r[box_c]])).iloc[0]) if box_c and box_c in r else "-"
                                    rows_display.append({
                                        "MID": str(r.get("MID", "")),
                                        "Qty": str(r.get("Qty", "")),
                                        "Box": box_val,
                                        "Harga": str(r.get("Harga", "")),
                                        "🔴INB": (sel == "INB"),
                                        "🔵HAN": (sel == "HAN"),
                                        "🟡OUT": (sel == "OUT"),
                                        "🟢HAM": (sel == "HAM"),
                                        "⚪SKR": (sel == "SKR"),
                                    })
                                
                                edited_df = st.data_editor(
                                    pd.DataFrame(rows_display),
                                    column_config={
                                        "MID": st.column_config.TextColumn("MID", disabled=True, width="small"),
                                        "Qty": st.column_config.TextColumn("Qty", disabled=True, width="small"),
                                        "Box": st.column_config.TextColumn("Box", disabled=True, width="small"),
                                        "Harga": st.column_config.TextColumn("Harga", disabled=True, width="small"),
                                        "🔴INB": st.column_config.CheckboxColumn("🔴INB", default=False, width="small"),
                                        "🔵HAN": st.column_config.CheckboxColumn("🔵HAN", default=False, width="small"),
                                        "🟡OUT": st.column_config.CheckboxColumn("🟡OUT", default=False, width="small"),
                                        "🟢HAM": st.column_config.CheckboxColumn("🟢HAM", default=False, width="small"),
                                        "⚪SKR": st.column_config.CheckboxColumn("⚪SKR", default=False, width="small"),
                                    },
                                    hide_index=True,
                                    use_container_width=True,
                                    key=f"editor_{filter_key}_{active_page}_{st.session_state[ver_key]}"
                                )
                                
                                need_refresh_editor = False
                                col_pairs = [("INB", "🔴INB"), ("HAN", "🔵HAN"), ("OUT", "🟡OUT"), ("HAM", "🟢HAM"), ("SKR", "⚪SKR")]
                                for idx, row in edited_df.iterrows():
                                    b_num = page_row_mapping[idx]
                                    prev_sel = st.session_state[filter_key].get(b_num, "")
                                    picked = [code for code, col_name in col_pairs if bool(row[col_name])]
                                    if len(picked) == 1:
                                        st.session_state[filter_key][b_num] = picked[0]
                                    elif len(picked) > 1:
                                        diff = [c for c in picked if c != prev_sel]
                                        st.session_state[filter_key][b_num] = diff[0] if diff else picked[-1]
                                        need_refresh_editor = True
                                    else:
                                        st.session_state[filter_key][b_num] = ""
                                if need_refresh_editor:
                                    st.session_state[ver_key] += 1
                                    st.rerun()

                        st.markdown("")
                        if st.button("💾 Simpan Semua Reason Zona Ini ke Google Sheet", type="primary", use_container_width=True):
                            if not LOG_WEBHOOK_URL:
                                st.error("LOG_WEBHOOK_URL belum disetting di Secrets!")
                            else:
                                updates_list = []
                                for b_num in all_zone_rows:
                                    code = st.session_state[filter_key].get(b_num, "")
                                    updates_list.append({
                                        "row_num": int(b_num),
                                        "reason": REASON_MAP.get(code, "")
                                    })
                                
                                with st.spinner("Menyimpan ke Google Sheet..."):
                                    try:
                                        resp = requests.post(
                                            LOG_WEBHOOK_URL.strip(),
                                            data={"action": "update_damage", "updates": json.dumps(updates_list)},
                                            timeout=10
                                        )
                                        if "SUCCESS" in resp.text:
                                            st.session_state[f"saved_wa_{filter_key}"] = build_wa_recap(
                                                pilih_tgl_cal, pilih_zona, user_nama, user_nik,
                                                df_filtered, st.session_state[filter_key], box_c, REASON_MAP
                                            )
                                            st.success("✅ Tersimpan ke Google Sheet! Rekap laporan WhatsApp siap di-copy di bawah:")
                                            st.cache_data.clear()
                                        else:
                                            st.error(f"Gagal menyimpan: {resp.text}")
                                    except Exception as e:
                                        st.error(f"Koneksi error: {e}")

                        live_wa_text = build_wa_recap(
                            pilih_tgl_cal, pilih_zona, user_nama, user_nik,
                            df_filtered, st.session_state[filter_key], box_c, REASON_MAP
                        )
                        show_expanded = f"saved_wa_{filter_key}" in st.session_state
                        with st.expander("📲 Auto-Rekap Laporan WhatsApp (Klik Ikon Copy di Pojok Kanan Kotak)", expanded=show_expanded):
                            st.code(live_wa_text, language="text")

                with tab_grafik:
                    render_grafik_damage(df_damage)
            else:
                st.info("ℹ️ Mode Lihat Grafik 3D (Input Reason khusus NIK Pengawas/Leader berawalan angka 9).")
                render_grafik_damage(df_damage)

    # =========================================================================
    # MODE 1 & 2: CHATBOT
    # =========================================================================
    else:
        if "messages" not in st.session_state:
            st.session_state.messages = []
            welcome_text = (
                "👋 **Selamat Datang di DC Marunda AI!**\n\n"
                "Silakan pilih menu layanan di atas:\n"
                "- **📦 Tanya Operasional**: Cek MID, Jadwal Kerja, KPI, T-Code, Analisa Damage (Total Value Bulanan & Brand tertinggi), atau **Cek Insentif Pribadi** *(Wajib login pakai NIK sendiri & sebutkan Kata Kunci pribadi Anda)*.\n"
                "- **💬 Obrolan di Luar Operasional**: Curhat, tanya rumus Excel, atau obrolan santai.\n"
                "- **⚠️ Laporan Warehouse Damage**: Kartu Tap 5 Warna ramah HP (khusus NIK kepala 9), Auto-Rekap WA & Grafik Analisa 3D."
            )
            st.session_state.messages.append({"role": "assistant", "content": welcome_text})

        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        placeholder_txt = "Tanya MID, jadwal, analisa damage, atau ketik Kata Kunci insentif..." if mode_pilihan == "📦 Tanya Operasional" else "Ketik pertanyaan santai, lagu, rumus Excel..."
        user_query = st.chat_input(f"Halo {user_nama}, {placeholder_txt}")

        if user_query:
            if not ACTIVE_KEYS:
                st.error("Gagal membaca GROQ_API_KEY di Secrets Streamlit!")
            else:
                st.session_state.messages.append({"role": "user", "content": user_query})
                with st.chat_message("user"):
                    st.markdown(user_query)

                if mode_pilihan == "📦 Tanya Operasional":
                    context_data = get_context_by_category(SHEET_ID, user_query, user_nik)
                    system_prompt = (
                        "Kamu adalah DC Marunda AI, asisten analisis & operasional resmi DC Marunda.\n"
                        + "Pengguna yang sedang login saat ini: " + str(user_nama) + " (NIK: " + str(user_nik) + ").\n\n"
                        + "ATURAN KETAT (MODE OPERASIONAL & KEAMANAN):\n"
                        + "1. KEAMANAN INSENTIF & PRIVASI NIK: Ikuti hasil verifikasi di [DATA TABEL OPERASIONAL DC MARUNDA]. Jika status TERKUNCI, tolak menampilkan insentif dan minta pengguna menyebutkan Kata Kunci pribadinya terlebih dahulu. Jika pengguna menanyakan insentif atau kata kunci milik NIK/orang lain, TOLAK dengan tegas!\n"
                        + "2. SATUAN DAMAGE ADALAH TOTAL BOX: Saat menjawab pertanyaan seputar warehouse damage, gunakan angka kolom 'Total Box' dan sampaikan Total Value Bulanan serta Brand tertinggi jika ditanya.\n"
                        + "3. JAWAB HANYA DARI DATA TERLAMPIR: Gunakan HANYA data dari [DATA TABEL OPERASIONAL DC MARUNDA]. Jangan mengarang jawaban.\n"
                        + "4. DILARANG MEMBUAT GAMBAR/LINK PALSU: Jangan pernah menulis sintaks gambar ![...](...) atau link URL eksternal. Arahkan ke tab 'Grafik & Analisa Eksekutif' untuk melihat grafik 3D.\n"
                        + "5. FORMAT TABEL RAPI: Gunakan tabel Markdown (`| Kolom | Kolom |`) atau poin-poin bersih, jangan dipisah koma.\n"
                        + "6. TANPA SAPAAN BERULANG: Langsung jawab inti pertanyaan tanpa mengucapkan 'Salam kenal' atau 'Halo'.\n\n"
                        + "[DATA TABEL OPERASIONAL DC MARUNDA]:\n" + str(context_data)
                    )
                else:
                    system_prompt = (
                        "Kamu adalah teman ngobrol AI Indonesia yang cerdas, luwes, humoris, dan nyambung.\n"
                        + "Lawan bicaramu: " + str(user_nama) + ".\n"
                        + "ATURAN WAJIB:\n"
                        + "1. PAHAM BAHASA GAUL & TANYA INDONESIA: Kata 'tahu?' atau 'tau?' di akhir kalimat adalah kata tanya ('apakah kamu tahu'), BUKAN makanan tahu.\n"
                        + "2. JANGAN MENGARANG FAKTA/LIRIK: Jelaskan fakta atau lagu Indonesia secara akurat dan santai. Jangan membuat link gambar palsu.\n"
                        + "3. JAWAB RINGKAS & ENAK DIBACA: Langsung ke inti obrolan tanpa mengulang 'Halo' atau 'Salam kenal'."
                    )

                with st.spinner("Memproses..."):
                    bot_reply = None
                    last_err = "Gagal memproses pesan."

                    messages_payload = [{"role": "system", "content": system_prompt}]
                    for msg in st.session_state.messages[-6:]:
                        messages_payload.append({"role": msg["role"], "content": msg["content"]})

                    PREFERRED_MODELS = [
                        "llama-3.3-70b-versatile",
                        "meta-llama/llama-4-scout-17b-16e-instruct",
                        "qwen/qwen3-32b",
                        "gemma2-9b-it",
                        "llama-3.1-8b-instant"
                    ]

                    for api_key in ACTIVE_KEYS:
                        try:
                            client = Groq(api_key=api_key)
                            all_models = [m.id for m in client.models.list().data]
                            target_models = [m for m in PREFERRED_MODELS if m in all_models]
                            for m in all_models:
                                if m not in target_models and "guard" not in m.lower() and "whisper" not in m.lower():
                                    target_models.append(m)

                            for model_name in target_models:
                                try:
                                    completion = client.chat.completions.create(
                                        model=model_name,
                                        messages=messages_payload,
                                        temperature=0.1 if mode_pilihan == "📦 Tanya Operasional" else 0.3,
                                        max_tokens=500
                                    )
                                    bot_reply = completion.choices[0].message.content
                                    if bot_reply:
                                        break
                                except Exception as m_err:
                                    last_err = str(m_err)
                                    continue
                            if bot_reply:
                                break
                        except Exception as err:
                            last_err = str(err)
                            continue

                    if bot_reply:
                        with st.chat_message("assistant"):
                            st.markdown(bot_reply)
                        st.session_state.messages.append({"role": "assistant", "content": bot_reply})
                        log_chat_to_sheet(user_nik, user_nama, f"[{mode_pilihan}] {user_query}", bot_reply)
                    else:
                        st.error(f"Gagal memproses pesan: {last_err}")

else:
    st.chat_input("🔒 Akses Dikunci: Masukkan NIK resmi Anda di sidebar terlebih dahulu...", disabled=True)
