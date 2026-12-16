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

def clean_numeric_series(series):
    cleaned = series.fillna("0").astype(str).str.replace(r'[^0-9]', '', regex=True)
    return pd.to_numeric(cleaned, errors='coerce').fillna(0).abs()

def format_rupiah(val):
    return f"Rp {int(val):,}".replace(",", ".")

def get_damage_analytics_context(sheet_id):
    df = load_sheet_df(sheet_id, "Warehouse Damage")
    if df.empty:
        return "\n--- DATA WAREHOUSE DAMAGE: Kosong atau tidak ditemukan ---\n"
    
    df_calc = df.copy()
    df_calc["Qty_Num"] = clean_numeric_series(df_calc["Qty"]) if "Qty" in df_calc.columns else 0
    df_calc["Harga_Num"] = clean_numeric_series(df_calc["Harga"]) if "Harga" in df_calc.columns else 0
    
    summary_parts = ["\n--- ANALISA & REKAPITULASI DATA WAREHOUSE DAMAGE ---"]
    summary_parts.append(f"Total Item: {len(df_calc)} baris | Total Qty: {int(df_calc['Qty_Num'].sum())} | Total Nilai: {format_rupiah(df_calc['Harga_Num'].sum())}")
    
    if "Bulan" in df_calc.columns:
        rekap_bulan = df_calc.groupby("Bulan", dropna=False).agg(Total_Qty=("Qty_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_bulan["Total_Qty"] = rekap_bulan["Total_Qty"].astype(int).astype(str)
        rekap_bulan["Total_Nilai"] = rekap_bulan["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER BULAN]:\n" + df_to_clean_table(rekap_bulan))
        
    if "Brand" in df_calc.columns:
        rekap_brand = df_calc.groupby("Brand", dropna=False).agg(Total_Qty=("Qty_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_brand["Total_Qty"] = rekap_brand["Total_Qty"].astype(int).astype(str)
        rekap_brand["Total_Nilai"] = rekap_brand["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER BRAND]:\n" + df_to_clean_table(rekap_brand))
        
    if "Zona" in df_calc.columns:
        rekap_zona = df_calc.groupby("Zona", dropna=False).agg(Total_Qty=("Qty_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_zona["Total_Qty"] = rekap_zona["Total_Qty"].astype(int).astype(str)
        rekap_zona["Total_Nilai"] = rekap_zona["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER ZONA]:\n" + df_to_clean_table(rekap_zona))
        
    if "Reason" in df_calc.columns:
        df_calc["Reason_Clean"] = df_calc["Reason"].fillna("Belum Diisi").replace("", "Belum Diisi")
        rekap_reason = df_calc.groupby("Reason_Clean").agg(Total_Qty=("Qty_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_reason["Total_Qty"] = rekap_reason["Total_Qty"].astype(int).astype(str)
        rekap_reason["Total_Nilai"] = rekap_reason["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER REASON]:\n" + df_to_clean_table(rekap_reason))

    summary_parts.append("\n[DETAIL DATA WAREHOUSE DAMAGE]:\n" + df_to_clean_table(df.tail(50)))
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
    # KEAMANAN KETAT: Validasi kecocokan NIK Login + Kata Kunci langsung di Python
    df_insentif = load_sheet_df(sheet_id, "INSENTIF")
    if df_insentif.empty:
        return "\n--- STATUS KEAMANAN INSENTIF: Tab INSENTIF tidak tersedia ---\n"
    
    nik_col = next((c for c in df_insentif.columns if "nik" in c.lower()), df_insentif.columns[0])
    key_col = next((c for c in df_insentif.columns if "kunci" in c.lower() or "pass" in c.lower() or "sandi" in c.lower()), None)
    
    df_insentif[nik_col] = df_insentif[nik_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
    clean_login_nik = str(user_nik).strip()
    
    # Tolak jika user mengetik NIK orang lain di chat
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
            
        # Cek apakah kata kunci yang benar ada di dalam kalimat pertanyaan user
        if valid_keyword in query.lower():
            # Hapus kolom Kata Kunci sebelum dikirim ke AI agar tidak pernah bocor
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
    
    # PRIORITAS 1: Cek Insentif & Keamanan Kata Kunci (Juga cek apakah query berisi kata kunci user)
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

    # PRIORITAS 2: Warehouse Damage
    damage_keywords = ["damage", "rusak", "bad stock", "bad-stock", "bs", "reason", "hama", "skr", "handling"]
    if any(k in q for k in damage_keywords):
        return get_damage_analytics_context(sheet_id)
        
    # PRIORITAS 3: MID / Barang
    mid_keywords = ["mid", "barang", "produk", "desc", "mg2", "pcs in box", "pcs inbox", "sebox", "shelf life", "expired", "ed", "75%", "varian", "ukuran"]
    if any(k in q for k in mid_keywords):
        return search_mid_data(sheet_id, query)
        
    # PRIORITAS 4: KPI, Pencapaian, T-Code
    elif any(k in q for k in ["kpi", "whu", "ofr"]):
        return load_sheet_tab(sheet_id, "KPI")
    elif any(k in q for k in ["pencapaian", "box", "pcs", "lead time"]):
        return load_sheet_tab(sheet_id, "PENCAPAIAN")
    elif any(k in q for k in ["tcode", "t-code", "code", "sap", "spkb", "wavepick", "running"]):
        return load_sheet_tab(sheet_id, "T-CODE")
        
    # PRIORITAS 5: Identitas & Jadwal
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
    # MODE 3: LAPORAN WAREHOUSE DAMAGE (HAK AKSES HANYA NIK KEPALA 9)
    # =========================================================================
    if mode_pilihan == "⚠️ Laporan Warehouse Damage":
        col_title, col_ref = st.columns([4, 1])
        with col_title:
            st.subheader("⚠️ Warehouse Damage")
        with col_ref:
            if st.button("🔄 Refresh"):
                st.cache_data.clear()
                st.rerun()

        df_damage = load_sheet_df(SHEET_ID, "Warehouse Damage")
        
        if df_damage.empty:
            st.warning("Tab 'Warehouse Damage' masih kosong.")
        else:
            is_pengawas_9 = str(user_nik).strip().startswith("9")

            def render_grafik_damage(df_src):
                df_chart = df_src.copy()
                df_chart["Qty_Num"] = clean_numeric_series(df_chart["Qty"]) if "Qty" in df_chart.columns else 0
                df_chart["Harga_Num"] = clean_numeric_series(df_chart["Harga"]) if "Harga" in df_chart.columns else 0
                
                m1, m2 = st.columns(2)
                m1.metric("Total Qty Damage", f"{int(df_chart['Qty_Num'].sum()):,} Box/Pcs")
                m2.metric("Total Nilai Damage", format_rupiah(df_chart['Harga_Num'].sum()))
                
                st.markdown("**1. Grafik Damage per Reason (Qty)**")
                if "Reason" in df_chart.columns:
                    df_chart["Reason_Label"] = df_chart["Reason"].fillna("Belum Diisi").replace("", "Belum Diisi").astype(str).str.strip()
                    chart_reason = df_chart.groupby("Reason_Label", as_index=False)["Qty_Num"].sum()
                    chart_reason = chart_reason[chart_reason["Qty_Num"] > 0]
                    st.bar_chart(chart_reason.set_index("Reason_Label")["Qty_Num"])
                
                st.markdown("**2. Grafik Damage per Brand (Nilai Harga)**")
                if "Brand" in df_chart.columns:
                    df_brand = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    chart_brand = df_brand.groupby("Brand", as_index=False)["Harga_Num"].sum()
                    chart_brand = chart_brand[chart_brand["Harga_Num"] > 0]
                    st.bar_chart(chart_brand.set_index("Brand")["Harga_Num"])
                    
                st.markdown("**3. Grafik Damage per Zona (Qty)**")
                if "Zona" in df_chart.columns:
                    df_zona = df_chart[df_chart["Zona"].notna() & (df_chart["Zona"].astype(str).str.strip() != "")]
                    chart_zona = df_zona.groupby("Zona", as_index=False)["Qty_Num"].sum()
                    chart_zona = chart_zona[chart_zona["Qty_Num"] > 0]
                    st.bar_chart(chart_zona.set_index("Zona")["Qty_Num"])

            if is_pengawas_9:
                tab_input, tab_grafik = st.tabs(["📝 Input Reason (HP)", "📊 Grafik Analisa Damage"])
                
                with tab_input:
                    df_damage["Baris_Sheet"] = df_damage.index + 2
                    wib_now = datetime.now(timezone(timedelta(hours=7))).date()
                    
                    col_f1, col_f2 = st.columns(2)
                    with col_f1:
                        pilih_tgl_cal = st.date_input("📅 Tanggal:", value=wib_now, format="DD/MM/YYYY")
                    with col_f2:
                        zona_list = df_damage["Zona"].dropna().astype(str).str.strip().unique().tolist() if "Zona" in df_damage.columns else []
                        list_zona = sorted([z for z in zona_list if z != ""])
                        pilih_zona = st.selectbox("📍 Zona:", list_zona) if list_zona else None
                    
                    df_filtered = df_damage.copy()
                    if pilih_tgl_cal and "Tanggal" in df_filtered.columns:
                        tgl_str_clean = df_filtered["Tanggal"].fillna("").astype(str).str.strip().str.replace(".", "/", regex=False)
                        parsed_dates = pd.to_datetime(tgl_str_clean, dayfirst=True, errors="coerce").dt.date
                        df_filtered = df_filtered[parsed_dates == pilih_tgl_cal]
                        
                    if pilih_zona and "Zona" in df_filtered.columns:
                        df_filtered = df_filtered[df_filtered["Zona"].astype(str).str.strip() == pilih_zona]
                    
                    if df_filtered.empty:
                        st.info(f"Tidak ada data damage pada tanggal **{pilih_tgl_cal.strftime('%d/%m/%Y')}** untuk zona tersebut.")
                    else:
                        if "Desc" in df_filtered.columns:
                            df_filtered = df_filtered.sort_values(by="Desc", ascending=True)
                        
                        row_mapping = df_filtered["Baris_Sheet"].tolist()
                        st.caption(f"Total **{len(df_filtered)}** item. Pilih **Reason** lalu klik Simpan:")
                        
                        opsi_reason = ["", "Inbound", "SKR", "Outbound", "Handling", "Hama"]
                        if "Reason" not in df_filtered.columns:
                            df_filtered["Reason"] = ""
                        df_filtered["Reason"] = df_filtered["Reason"].fillna("").astype(str).str.strip()
                        for r_val in df_filtered["Reason"].unique():
                            if r_val and r_val not in opsi_reason:
                                opsi_reason.append(r_val)
                        
                        display_cols = ["MID", "Qty", "Uom", "Harga", "Reason"]
                        avail_cols = [c for c in display_cols if c in df_filtered.columns]
                        df_to_edit = df_filtered[avail_cols].reset_index(drop=True)
                        
                        edited_df = st.data_editor(
                            df_to_edit,
                            column_config={
                                "MID": st.column_config.TextColumn("MID", disabled=True),
                                "Qty": st.column_config.TextColumn("Qty", disabled=True),
                                "Uom": st.column_config.TextColumn("Uom", disabled=True),
                                "Harga": st.column_config.TextColumn("Harga", disabled=True),
                                "Reason": st.column_config.SelectboxColumn(
                                    "Reason",
                                    options=opsi_reason,
                                    required=False
                                )
                            },
                            hide_index=True,
                            use_container_width=True
                        )
                        
                        if st.button("💾 Simpan Reason", type="primary", use_container_width=True):
                            if not LOG_WEBHOOK_URL:
                                st.error("LOG_WEBHOOK_URL belum disetting di Secrets!")
                            else:
                                updates_list = []
                                for idx, row in edited_df.iterrows():
                                    updates_list.append({
                                        "row_num": int(row_mapping[idx]),
                                        "reason": str(row["Reason"]).strip()
                                    })
                                
                                with st.spinner("Menyimpan..."):
                                    try:
                                        resp = requests.post(
                                            LOG_WEBHOOK_URL.strip(),
                                            data={"action": "update_damage", "updates": json.dumps(updates_list)},
                                            timeout=10
                                        )
                                        if "SUCCESS" in resp.text:
                                            st.success("✅ Tersimpan ke Google Sheet!")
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
                "- **📦 Tanya Operasional**: Cek MID, Jadwal Kerja, KPI, T-Code, Analisa Damage, atau **Cek Insentif Pribadi** *(Wajib login pakai NIK sendiri & sebutkan Kata Kunci pribadi Anda)*.\n"
                "- **💬 Obrolan di Luar Operasional**: Curhat, tanya rumus Excel, atau obrolan santai.\n"
                "- **⚠️ Laporan Warehouse Damage**: Input Reason (khusus NIK kepala 9) & Grafik Analisa."
            )
            st.session_state.messages.append({"role": "assistant", "content": welcome_text})

        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        placeholder_txt = "Tanya MID, jadwal, atau ketik Kata Kunci insentif Anda..." if mode_pilihan == "📦 Tanya Operasional" else "Ketik pertanyaan santai, lagu, rumus Excel..."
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
                        + "2. JAWAB HANYA DARI DATA TERLAMPIR: Gunakan HANYA data dari [DATA TABEL OPERASIONAL DC MARUNDA]. Jangan mengarang jawaban.\n"
                        + "3. DILARANG MEMBUAT GAMBAR/LINK PALSU: Jangan pernah menulis sintaks gambar ![...](...) atau link URL eksternal. Arahkan ke tab 'Grafik Analisa Damage' untuk melihat grafik.\n"
                        + "4. FORMAT TABEL RAPI: Gunakan tabel Markdown (`| Kolom | Kolom |`) atau poin-poin bersih, jangan dipisah koma.\n"
                        + "5. TANPA SAPAAN BERULANG: Langsung jawab inti pertanyaan tanpa mengucapkan 'Salam kenal' atau 'Halo'.\n\n"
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
