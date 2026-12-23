import streamlit as st
import pandas as pd
from groq import Groq
import requests
import json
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
    if val == int(val):
        return f"{int(val):,}".replace(",", ".")
    return f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def get_box_col_name(df):
    return next((c for c in df.columns if "total box" in c.lower()), "Qty" if "Qty" in df.columns else None)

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
        rekap_bulan = df_calc.groupby("Bulan", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_bulan["Total_Box"] = rekap_bulan["Total_Box"].apply(format_box) + " Box"
        rekap_bulan["Total_Nilai"] = rekap_bulan["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER BULAN]:\n" + df_to_clean_table(rekap_bulan))
        
        if "Brand" in df_calc.columns:
            top_brand_rows = []
            for bln, grp in df_calc.groupby("Bulan", dropna=False):
                grp_brand = grp.groupby("Brand", dropna=False).agg(Box=("Box_Num", "sum"), Nilai=("Harga_Num", "sum")).reset_index()
                if not grp_brand.empty:
                    top_val_row = grp_brand.sort_values(by="Nilai", ascending=False).iloc[0]
                    top_qty_row = grp_brand.sort_values(by="Box", ascending=False).iloc[0]
                    top_brand_rows.append({
                        "Bulan": str(bln),
                        "Brand_Termahal": f"{top_val_row['Brand']} ({format_rupiah(top_val_row['Nilai'])})",
                        "Brand_Terbanyak_Box": f"{top_qty_row['Brand']} ({format_box(top_qty_row['Box'])} Box)"
                    })
            if top_brand_rows:
                summary_parts.append("\n[BRAND PALING TINGGI SETIAP BULAN]:\n" + df_to_clean_table(pd.DataFrame(top_brand_rows)))
        
    if "Brand" in df_calc.columns:
        rekap_brand = df_calc.groupby("Brand", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_brand = rekap_brand.sort_values(by="Total_Nilai", ascending=False)
        rekap_brand["Total_Box"] = rekap_brand["Total_Box"].apply(format_box) + " Box"
        rekap_brand["Total_Nilai"] = rekap_brand["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER BRAND (URUT NILAI TERTINGGI)]:\n" + df_to_clean_table(rekap_brand))
        
    if "Zona" in df_calc.columns:
        rekap_zona = df_calc.groupby("Zona", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_zona["Total_Box"] = rekap_zona["Total_Box"].apply(format_box) + " Box"
        rekap_zona["Total_Nilai"] = rekap_zona["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER ZONA]:\n" + df_to_clean_table(rekap_zona))
        
    if "Reason" in df_calc.columns:
        df_calc["Reason_Clean"] = df_calc["Reason"].fillna("Belum Diisi").replace("", "Belum Diisi")
        rekap_reason = df_calc.groupby("Reason_Clean").agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_reason["Total_Box"] = rekap_reason["Total_Box"].apply(format_box) + " Box"
        rekap_reason["Total_Nilai"] = rekap_reason["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER REASON]:\n" + df_to_clean_table(rekap_reason))

    summary_parts.append("\n[DETAIL DATA WAREHOUSE DAMAGE (40 BARIS TERAKHIR)]:\n" + df_to_clean_table(df.tail(40)))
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
    # MODE 3: LAPORAN WAREHOUSE DAMAGE (5 KODE WARNA CEKLIS + GRAFIK ANALISA)
    # =========================================================================
    if mode_pilihan == "⚠️ Laporan Warehouse Damage":
        col_title, col_ref = st.columns([4, 1])
        with col_title:
            st.subheader("⚠️ Warehouse Damage")
        with col_ref:
            if st.button("🔄 Refresh"):
                st.cache_data.clear()
                for k in list(st.session_state.keys()):
                    if k.startswith("dmg_") or k.startswith("ver_dmg_"):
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
                df_chart = df_src.copy()
                df_chart["Parsed_Date"] = parse_sheet_dates(df_chart)
                valid_dates = df_chart["Parsed_Date"].dropna()
                
                min_dt = valid_dates.min() if not valid_dates.empty else wib_now
                max_dt = max(valid_dates.max(), wib_now) if not valid_dates.empty else wib_now
                
                st.markdown("##### 📅 Filter Rentang Tanggal Analisa")
                c_tgl1, c_tgl2 = st.columns(2)
                with c_tgl1:
                    tgl_awal = st.date_input("Dari Tanggal:", value=min_dt, format="DD/MM/YYYY", key="analisa_tgl_awal")
                with c_tgl2:
                    tgl_akhir = st.date_input("Sampai Tanggal:", value=max_dt, format="DD/MM/YYYY", key="analisa_tgl_akhir")
                
                if tgl_awal and tgl_akhir:
                    df_chart = df_chart[(df_chart["Parsed_Date"] >= tgl_awal) & (df_chart["Parsed_Date"] <= tgl_akhir)]
                
                if df_chart.empty:
                    st.info("Tidak ada data damage pada rentang tanggal yang dipilih.")
                    return

                box_col = get_box_col_name(df_chart)
                df_chart["Box_Num"] = clean_decimal_series(df_chart[box_col]) if box_col else 0.0
                df_chart["Harga_Num"] = clean_rupiah_series(df_chart["Harga"]) if "Harga" in df_chart.columns else 0
                
                m1, m2 = st.columns(2)
                m1.metric("Total Damage (Box)", f"{format_box(df_chart['Box_Num'].sum())} Box")
                m2.metric("Total Nilai Damage", format_rupiah(df_chart['Harga_Num'].sum()))
                
                if "Brand" in df_chart.columns:
                    df_b_clean = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    if not df_b_clean.empty:
                        grp_b = df_b_clean.groupby("Brand", as_index=False).agg(Total_Box=("Box_Num", "sum"), Total_Harga=("Harga_Num", "sum"))
                        top_mahal = grp_b.sort_values(by="Total_Harga", ascending=False).iloc[0]
                        top_banyak = grp_b.sort_values(by="Total_Box", ascending=False).iloc[0]
                        
                        h1, h2 = st.columns(2)
                        h1.info(f"💸 **Paling Mahal:**\n**{top_mahal['Brand']}** ({format_rupiah(top_mahal['Total_Harga'])})")
                        h2.warning(f"📦 **Paling Banyak:**\n**{top_banyak['Brand']}** ({format_box(top_banyak['Total_Box'])} Box)")

                st.markdown("---")
                
                if "Bulan" in df_chart.columns and "Brand" in df_chart.columns:
                    st.markdown("**🏆 Brand Paling Tinggi Setiap Bulannya**")
                    monthly_top = []
                    for bln, grp in df_chart.groupby("Bulan", dropna=False):
                        grp_b = grp[grp["Brand"].notna() & (grp["Brand"].astype(str).str.strip() != "")].groupby("Brand", as_index=False).agg(Box=("Box_Num", "sum"), Harga=("Harga_Num", "sum"))
                        if not grp_b.empty:
                            t_hrg = grp_b.sort_values(by="Harga", ascending=False).iloc[0]
                            t_box = grp_b.sort_values(by="Box", ascending=False).iloc[0]
                            monthly_top.append({
                                "Bulan": str(bln),
                                "Brand Termahal (Rp)": f"{t_hrg['Brand']} ({format_rupiah(t_hrg['Harga'])})",
                                "Brand Terbanyak (Box)": f"{t_box['Brand']} ({format_box(t_box['Box'])} Box)"
                            })
                    if monthly_top:
                        st.dataframe(pd.DataFrame(monthly_top), hide_index=True, use_container_width=True)

                st.markdown("**1. Grafik Damage per Reason (Total Box)**")
                if "Reason" in df_chart.columns:
                    df_chart["Reason_Label"] = df_chart["Reason"].fillna("Belum Diisi").replace("", "Belum Diisi").astype(str).str.strip()
                    chart_reason = df_chart.groupby("Reason_Label", as_index=False)["Box_Num"].sum()
                    chart_reason = chart_reason[chart_reason["Box_Num"] > 0]
                    st.bar_chart(chart_reason.set_index("Reason_Label")["Box_Num"])
                
                st.markdown("**2. Grafik Damage per Brand (Nilai Rupiah)**")
                if "Brand" in df_chart.columns:
                    df_brand = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    chart_brand = df_brand.groupby("Brand", as_index=False)["Harga_Num"].sum()
                    chart_brand = chart_brand[chart_brand["Harga_Num"] > 0]
                    st.bar_chart(chart_brand.set_index("Brand")["Harga_Num"])
                    
                st.markdown("**3. Grafik Damage per Zona (Total Box)**")
                if "Zona" in df_chart.columns:
                    df_zona = df_chart[df_chart["Zona"].notna() & (df_chart["Zona"].astype(str).str.strip() != "")]
                    chart_zona = df_zona.groupby("Zona", as_index=False)["Box_Num"].sum()
                    chart_zona = chart_zona[chart_zona["Qty_Num" if "Qty_Num" in chart_zona else "Box_Num"] > 0]
                    st.bar_chart(chart_zona.set_index("Zona")["Box_Num"])

            if is_pengawas_9:
                tab_input, tab_grafik = st.tabs(["📝 Input Reason (HP)", "📊 Grafik Analisa Damage"])
                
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
                        
                        row_mapping = [int(x) for x in df_filtered["Baris_Sheet"].tolist()]
                        box_c = get_box_col_name(df_filtered)
                        
                        filter_key = f"dmg_{pilih_tgl_cal}_{pilih_zona}"
                        ver_key = f"ver_{filter_key}"
                        
                        REASON_MAP = {
                            "INB": "Inbound",
                            "HAN": "Handling",
                            "OUT": "Outbound",
                            "HAM": "Hama",
                            "SKR": "SKR"
                        }
                        REVERSE_MAP = {v.lower(): k for k, v in REASON_MAP.items()}
                        
                        if filter_key not in st.session_state:
                            init_reasons = {}
                            for _, r in df_filtered.iterrows():
                                r_sheet = str(r.get("Reason", "")).strip().lower()
                                init_reasons[int(r["Baris_Sheet"])] = REVERSE_MAP.get(r_sheet, "")
                            st.session_state[filter_key] = init_reasons
                        
                        if ver_key not in st.session_state:
                            st.session_state[ver_key] = 0
                        
                        current_reasons = st.session_state[filter_key]
                        terisi_count = sum(1 for b in row_mapping if current_reasons.get(b, "") != "")
                        
                        # Jembatan Visual 5 Kode Warna
                        st.markdown(
                            "🔴 **INB** = Inbound &nbsp;|&nbsp; 🔵 **HAN** = Handling &nbsp;|&nbsp; "
                            "🟡 **OUT** = Outbound &nbsp;|&nbsp; 🟢 **HAM** = Hama &nbsp;|&nbsp; ⚪ **SKR** = SKR"
                        )
                        st.caption(f"Progress Input: **{terisi_count} / {len(row_mapping)}** item terisi. Centang kotak warna di bawah:")
                        
                        rows_display = []
                        for _, r in df_filtered.iterrows():
                            b_num = int(r["Baris_Sheet"])
                            sel = current_reasons.get(b_num, "")
                            box_val = format_box(clean_decimal_series(pd.Series([r[box_c]])).iloc[0]) if box_c and box_c in r else "-"
                            rows_display.append({
                                "MID": str(r.get("MID", "")),
                                "Qty": str(r.get("Qty", "")),
                                "Uom": str(r.get("Uom", "")),
                                "Box": box_val,
                                "Harga": str(r.get("Harga", "")),
                                "🔴INB": (sel == "INB"),
                                "🔵HAN": (sel == "HAN"),
                                "🟡OUT": (sel == "OUT"),
                                "🟢HAM": (sel == "HAM"),
                                "⚪SKR": (sel == "SKR"),
                            })
                        
                        df_to_edit = pd.DataFrame(rows_display)
                        
                        edited_df = st.data_editor(
                            df_to_edit,
                            column_config={
                                "MID": st.column_config.TextColumn("MID", disabled=True, width="small"),
                                "Qty": st.column_config.TextColumn("Qty", disabled=True, width="small"),
                                "Uom": st.column_config.TextColumn("Uom", disabled=True, width="small"),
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
                            key=f"editor_{filter_key}_{st.session_state[ver_key]}"
                        )
                        
                        # Pastikan hanya 1 ceklis aktif per baris (radio-checkbox behavior)
                        need_refresh_editor = False
                        new_reasons = dict(current_reasons)
                        col_pairs = [
                            ("INB", "🔴INB"),
                            ("HAN", "🔵HAN"),
                            ("OUT", "🟡OUT"),
                            ("HAM", "🟢HAM"),
                            ("SKR", "⚪SKR"),
                        ]
                        
                        for idx, row in edited_df.iterrows():
                            b_num = row_mapping[idx]
                            prev_sel = current_reasons.get(b_num, "")
                            picked = [code for code, col_name in col_pairs if bool(row[col_name])]
                            
                            if len(picked) == 1:
                                new_reasons[b_num] = picked[0]
                            elif len(picked) > 1:
                                diff = [c for c in picked if c != prev_sel]
                                new_reasons[b_num] = diff[0] if diff else picked[-1]
                                need_refresh_editor = True
                            else:
                                new_reasons[b_num] = ""
                                
                        st.session_state[filter_key] = new_reasons
                        if need_refresh_editor:
                            st.session_state[ver_key] += 1
                            st.rerun()
                        
                        # TOMBOL BANTU CEPAT (TARIK CEKLIS KE BAWAH & ISI WARNA)
                        c_act1, c_act2 = st.columns([3, 1])
                        with c_act1:
                            if st.button("⏬ Tarik Ceklis ke Bawah (Ikuti Ceklis Atasnya)", use_container_width=True):
                                last_code = ""
                                for b_num in row_mapping:
                                    c_val = st.session_state[filter_key].get(b_num, "")
                                    if c_val:
                                        last_code = c_val
                                    elif last_code:
                                        st.session_state[filter_key][b_num] = last_code
                                st.session_state[ver_key] += 1
                                st.rerun()
                        with c_act2:
                            if st.button("🗑️ Reset", use_container_width=True):
                                for b_num in row_mapping:
                                    st.session_state[filter_key][b_num] = ""
                                st.session_state[ver_key] += 1
                                st.rerun()
                        
                        st.caption("Atau klik tombol warna di bawah untuk mengisi semua baris yang masih kosong:")
                        tb1, tb2, tb3, tb4, tb5 = st.columns(5)
                        
                        def apply_color_bulk(code):
                            has_empty = any(st.session_state[filter_key].get(b, "") == "" for b in row_mapping)
                            for b_num in row_mapping:
                                if has_empty:
                                    if st.session_state[filter_key].get(b_num, "") == "":
                                        st.session_state[filter_key][b_num] = code
                                else:
                                    st.session_state[filter_key][b_num] = code
                            st.session_state[ver_key] += 1
                            st.rerun()
                        
                        if tb1.button("🔴 INB", use_container_width=True):
                            apply_color_bulk("INB")
                        if tb2.button("🔵 HAN", use_container_width=True):
                            apply_color_bulk("HAN")
                        if tb3.button("🟡 OUT", use_container_width=True):
                            apply_color_bulk("OUT")
                        if tb4.button("🟢 HAM", use_container_width=True):
                            apply_color_bulk("HAM")
                        if tb5.button("⚪ SKR", use_container_width=True):
                            apply_color_bulk("SKR")
                        
                        st.markdown("")
                        if st.button("💾 Simpan Reason ke Google Sheet", type="primary", use_container_width=True):
                            if not LOG_WEBHOOK_URL:
                                st.error("LOG_WEBHOOK_URL belum disetting di Secrets!")
                            else:
                                updates_list = []
                                for b_num in row_mapping:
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
                                            st.success("✅ Tersimpan! Data Reason berhasil diperbarui ke Google Sheet.")
                                            st.cache_data.clear()
                                        else:
                                            st.error(f"Gagal menyimpan: {resp.text}")
                                    except Exception as e:
                                        st.error(f"Koneksi error: {e}")

                with tab_grafik:
                    render_grafik_damage(df_damage)
            else:
                st.info("ℹ️ Mode Lihat Grafik (Input Reason khusus NIK Pengawas/Leader berawalan angka 9).")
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
                "- **📦 Tanya Operasional**: Cek MID, Jadwal Kerja, KPI, T-Code, Analisa Damage (Total Box & Brand tertinggi per bulan), atau **Cek Insentif Pribadi** *(Wajib login pakai NIK sendiri & sebutkan Kata Kunci pribadi Anda)*.\n"
                "- **💬 Obrolan di Luar Operasional**: Curhat, tanya rumus Excel, atau obrolan santai.\n"
                "- **⚠️ Laporan Warehouse Damage**: Input Ceklis 5 Warna (khusus NIK kepala 9) & Grafik Analisa."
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
                        + "2. SATUAN DAMAGE ADALAH TOTAL BOX: Saat menjawab pertanyaan seputar warehouse damage, gunakan angka kolom 'Total Box' (bukan kolom Qty mentah yang bercampur PCS dan BOX). Sampaikan juga brand paling tinggi/mahal jika ditanya.\n"
                        + "3. JAWAB HANYA DARI DATA TERLAMPIR: Gunakan HANYA data dari [DATA TABEL OPERASIONAL DC MARUNDA]. Jangan mengarang jawaban.\n"
                        + "4. DILARANG MEMBUAT GAMBAR/LINK PALSU: Jangan pernah menulis sintaks gambar ![...](...) atau link URL eksternal. Arahkan ke tab 'Grafik Analisa Damage' untuk melihat grafik visual.\n"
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
