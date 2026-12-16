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
    # Encode nama tab agar spasi (misal 'Warehouse Damage') terbaca sempurna oleh Google
    encoded_tab = quote(str(tab_name).strip())
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={encoded_tab}"
    try:
        df = pd.read_csv(url, dtype=str)
        df = df.dropna(how="all")
        df.columns = [str(col).strip() for col in df.columns]
        return df
    except Exception:
        return pd.DataFrame()

def load_sheet_tab(sheet_id, tab_name):
    df = load_sheet_df(sheet_id, tab_name)
    if not df.empty:
        return f"\n--- DATA TAB: {tab_name} ---\n" + df.to_csv(index=False)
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
        return f"\n--- DATA IDENTITAS & JADWAL KARYAWAN (DITEMUKAN {len(filtered_df)} ORANG RELEVAN) ---\n" + filtered_df.head(25).to_csv(index=False)
    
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
    
    # Bersihkan format MID di dataframe agar spasi/desimal tidak mengganggu
    df_mid[mid_col] = df_mid[mid_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
    
    # 1. Cek jika query menanyakan yang satu MG2 dengan suatu MID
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

    # 2. Cek kecocokan langsung nomor MID (misal: 20030, 10014, 1120081)
    if filtered_df.empty:
        for word in words:
            if word.isdigit() and len(word) >= 4:
                exact_mid = df_mid[df_mid[mid_col] == word]
                if not exact_mid.empty:
                    filtered_df = exact_mid
                    break

    # 3. Pencarian Fleksibel Multi-Keyword (Nama Barang / Deskripsi / MG2)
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
        return f"\n--- DATA TAB MID (HASIL PENCARIAN RELEVAN) ---\n" + filtered_df.head(30).to_csv(index=False)
    
    return "\n--- DATA TAB MID: TIDAK DITEMUKAN BARANG YANG COCOK DENGAN PENCARIAN INI ---\n"

def get_user_insentif_data(sheet_id, user_nik):
    df_insentif = load_sheet_df(sheet_id, "INSENTIF")
    if not df_insentif.empty:
        nik_col = next((c for c in df_insentif.columns if "nik" in c.lower()), df_insentif.columns[0])
        df_insentif[nik_col] = df_insentif[nik_col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
        user_data = df_insentif[df_insentif[nik_col] == str(user_nik).strip()]
        if not user_data.empty:
            return f"\n--- DATA INSENTIF KHUSUS KARYAWAN LOGIN (NIK: {user_nik}) ---\n" + user_data.to_csv(index=False)
    return "\n--- DATA INSENTIF KHUSUS: Data tidak ditemukan untuk NIK ini ---\n"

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
    
    # PRIORITAS 1: Cek pertanyaan khusus MID / Barang
    mid_keywords = ["mid", "barang", "produk", "desc", "mg2", "pcs in box", "pcs inbox", "sebox", "shelf life", "expired", "ed", "75%", "varian", "ukuran"]
    if any(k in q for k in mid_keywords):
        return search_mid_data(sheet_id, query)
        
    # PRIORITAS 2: Cek pertanyaan Insentif
    elif any(k in q for k in ["insentif", "poin", "point", "kata kunci"]):
        return get_user_insentif_data(sheet_id, user_nik)
        
    # PRIORITAS 3: Cek KPI, Pencapaian, T-Code
    elif any(k in q for k in ["kpi", "whu", "ofr"]):
        return load_sheet_tab(sheet_id, "KPI")
    elif any(k in q for k in ["pencapaian", "box", "pcs", "lead time"]):
        return load_sheet_tab(sheet_id, "PENCAPAIAN")
    elif any(k in q for k in ["tcode", "t-code", "code", "sap", "spkb", "wavepick", "running"]):
        return load_sheet_tab(sheet_id, "T-CODE")
        
    # PRIORITAS 4: Cek Identitas & Jadwal Karyawan
    identitas_keywords = ["jadwal", "shift", "masuk jam", "jam berapa", "libur", "inbound", "outbound", "checker", "leader", "spv", "kepala gudang", "no hp", "nomor hp", "alamat", "email", "tanggal lahir", "tempat lahir", "karyawan", "zone", "bpjs", "ktp"]
    if any(k in q for k in identitas_keywords):
        return search_identitas_data(sheet_id, query)

    # PRIORITAS 5 (FALLBACK): Cek nama orang dulu di IDENTITAS, kalau tidak ketemu baru cari di MID
    ident_res = search_identitas_data(sheet_id, query)
    if "DITEMUKAN" in ident_res:
        return ident_res
    return search_mid_data(sheet_id, query)

# 6. Sidebar Input NIK & Validasi Ketat
st.sidebar.header("🔐 Access Control")
user_nik = st.sidebar.text_input("Masukkan NIK Anda:", value="", placeholder="Contoh: 5104001")

is_valid_user = False
user_nama = None

if user_nik:
    is_valid_user, user_nama = validate_and_get_user(SHEET_ID, user_nik)
    if is_valid_user:
        st.sidebar.success(f"👤 **{user_nama}**\nNIK: `{user_nik}`")
    else:
        st.sidebar.error("❌ NIK Tidak Terdaftar di Data Karyawan!")
else:
    st.sidebar.info("Masukkan NIK resmi di tab **IDENTITAS** untuk membuka akses.")

# 7. PILIHAN MODE UTAMA (3 TOMBOL DI BAWAH HEADER)
if is_valid_user:
    st.markdown("---")
    mode_pilihan = st.radio(
        "Pilih Menu Layanan:",
        ["📦 Tanya Operasional", "💬 Obrolan di Luar Operasional", "⚠️ Laporan Warehouse Damage"],
        horizontal=True
    )
    st.markdown("---")

    # =========================================================================
    # MODE 3: LAPORAN WAREHOUSE DAMAGE (FORM PENGAWAS)
    # =========================================================================
    if mode_pilihan == "⚠️ Laporan Warehouse Damage":
        col_title, col_ref = st.columns([4, 1])
        with col_title:
            st.subheader("⚠️ Input Reason Warehouse Damage")
        with col_ref:
            if st.button("🔄 Refresh"):
                st.cache_data.clear()
                st.rerun()

        df_damage = load_sheet_df(SHEET_ID, "Warehouse Damage")
        
        if df_damage.empty:
            st.warning("Tab 'Warehouse Damage' masih kosong atau gagal dimuat. Pastikan nama tab persis 'Warehouse Damage' dan klik Refresh.")
        else:
            # Simpan nomor baris asli Google Sheet (baris 1 adalah header, data mulai baris 2)
            df_damage["Baris_Sheet"] = df_damage.index + 2
            
            # Filter Tanggal & Zona
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                tgl_list = df_damage["Tanggal"].dropna().astype(str).str.strip().unique().tolist() if "Tanggal" in df_damage.columns else []
                list_tanggal = ["Semua Tanggal"] + sorted([t for t in tgl_list if t != ""])
                pilih_tgl = st.selectbox("📅 Pilih Tanggal:", list_tanggal)
            with col_f2:
                zona_list = df_damage["Zona"].dropna().astype(str).str.strip().unique().tolist() if "Zona" in df_damage.columns else []
                list_zona = ["Semua Zona"] + sorted([z for z in zona_list if z != ""])
                pilih_zona = st.selectbox("📍 Pilih Zona:", list_zona)
            
            # Terapkan filter
            df_filtered = df_damage.copy()
            if pilih_tgl != "Semua Tanggal" and "Tanggal" in df_filtered.columns:
                df_filtered = df_filtered[df_filtered["Tanggal"].astype(str).str.strip() == pilih_tgl]
            if pilih_zona != "Semua Zona" and "Zona" in df_filtered.columns:
                df_filtered = df_filtered[df_filtered["Zona"].astype(str).str.strip() == pilih_zona]
            
            if df_filtered.empty:
                st.info("Tidak ada data barang damage untuk filter Tanggal & Zona tersebut.")
            else:
                st.write(f"Ditemukan **{len(df_filtered)}** item. Pengawas cukup pilih **Reason** pada kolom paling kanan lalu klik **Simpan**:")
                
                opsi_reason = ["", "Inbound", "SKR", "Outbound", "Handling", "Hama"]
                if "Reason" not in df_filtered.columns:
                    df_filtered["Reason"] = ""
                df_filtered["Reason"] = df_filtered["Reason"].fillna("").astype(str).str.strip()
                # Pastikan nilai Reason yang sudah ada masuk dalam opsi dropdown agar tidak error
                for r_val in df_filtered["Reason"].unique():
                    if r_val and r_val not in opsi_reason:
                        opsi_reason.append(r_val)
                
                # Kolom yang ditampilkan sesuai tabel kamu (Tanggal s/d Harga + Reason)
                display_cols = ["Baris_Sheet", "Tanggal", "Bulan", "Zona", "MID", "Desc", "Qty", "Uom", "Plant", "Brand", "Harga", "Reason"]
                avail_cols = [c for c in display_cols if c in df_filtered.columns]
                
                edited_df = st.data_editor(
                    df_filtered[avail_cols],
                    column_config={
                        "Baris_Sheet": st.column_config.NumberColumn("Baris", disabled=True),
                        "Tanggal": st.column_config.TextColumn("Tanggal", disabled=True),
                        "Bulan": st.column_config.TextColumn("Bulan", disabled=True),
                        "Zona": st.column_config.TextColumn("Zona", disabled=True),
                        "MID": st.column_config.TextColumn("MID", disabled=True),
                        "Desc": st.column_config.TextColumn("Desc", disabled=True),
                        "Qty": st.column_config.TextColumn("Qty", disabled=True),
                        "Uom": st.column_config.TextColumn("Uom", disabled=True),
                        "Plant": st.column_config.TextColumn("Plant", disabled=True),
                        "Brand": st.column_config.TextColumn("Brand", disabled=True),
                        "Harga": st.column_config.TextColumn("Harga", disabled=True),
                        "Reason": st.column_config.SelectboxColumn(
                            "Reason (Pilih)",
                            help="Pilih penyebab kerusakan barang",
                            options=opsi_reason,
                            required=False
                        )
                    },
                    hide_index=True,
                    use_container_width=True
                )
                
                if st.button("💾 Simpan Reason ke Google Sheet", type="primary"):
                    if not LOG_WEBHOOK_URL:
                        st.error("LOG_WEBHOOK_URL belum disetting di Secrets!")
                    else:
                        updates_list = []
                        for _, row in edited_df.iterrows():
                            updates_list.append({
                                "row_num": int(row["Baris_Sheet"]),
                                "reason": str(row["Reason"]).strip()
                            })
                        
                        with st.spinner("Menyimpan data ke Google Sheet..."):
                            try:
                                resp = requests.post(
                                    LOG_WEBHOOK_URL.strip(),
                                    data={"action": "update_damage", "updates": json.dumps(updates_list)},
                                    timeout=10
                                )
                                if "SUCCESS" in resp.text:
                                    st.success("✅ Berhasil! Data Reason Warehouse Damage sudah tersimpan ke Google Sheet.")
                                    st.cache_data.clear()
                                else:
                                    st.error(f"Gagal menyimpan: {resp.text}")
                            except Exception as e:
                                st.error(f"Koneksi error: {e}")

    # =========================================================================
    # MODE 1 & 2: CHATBOT (OPERASIONAL KETAT vs DI LUAR OPERASIONAL)
    # =========================================================================
    else:
        if "messages" not in st.session_state:
            st.session_state.messages = []
            welcome_text = "👋 **Selamat Datang di DC Marunda AI!**\nSilakan pilih menu di atas:\n- **📦 Tanya Operasional**: Cek MID, Jadwal Kerja, Insentif, KPI, atau T-Code (100% akurat sesuai data sheet).\n- **💬 Obrolan di Luar Operasional**: Curhat, tanya rumus Excel, atau diskusi santai.\n- **⚠️ Laporan Warehouse Damage**: Form pengawas untuk mengisi Reason barang rusak per Tanggal & Zona."
            st.session_state.messages.append({"role": "assistant", "content": welcome_text})

        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        placeholder_txt = "Tanya info MID, jadwal, insentif, KPI..." if mode_pilihan == "📦 Tanya Operasional" else "Ketik curhatan, rumus Excel, atau obrolan santai..."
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
                        "Kamu adalah DC Marunda AI, asisten operasional resmi DC Marunda.\n"
                        + "Lawan bicaramu: " + str(user_nama) + " (NIK: " + str(user_nik) + ").\n\n"
                        + "ATURAN KETAT (MODE OPERASIONAL):\n"
                        + "1. JAWAB HANYA DARI DATA TABEL: Gunakan HANYA data dari [DATA TABEL OPERASIONAL DC MARUNDA] di bawah ini.\n"
                        + "2. DILARANG MENGARANG: Jika data tidak ditemukan dalam tabel, katakan dengan jujur bahwa data tersebut tidak ada di database DC Marunda. JANGAN mengarang jawaban umum!\n"
                        + "3. TANPA SAPAAN BERULANG: Langsung jawab pertanyaan tanpa mengucapkan 'Salam kenal' atau 'Halo'.\n"
                        + "4. KEAMANAN INSENTIF: DILARANG membocorkan isi kolom Kata kunci. Tampilkan data insentif HANYA JIKA kata kunci cocok.\n\n"
                        + "[DATA TABEL OPERASIONAL DC MARUNDA]:\n" + str(context_data)
                    )
                else:
                    system_prompt = (
                        "Kamu adalah teman ngobrol AI yang cerdas, asyik, empatik, dan humoris untuk karyawan DC Marunda.\n"
                        + "Lawan bicaramu bernama: " + str(user_nama) + ".\n"
                        + "INSTRUKSI:\n"
                        + "1. Pengguna sedang memilih mode OBROLAN DI LUAR OPERASIONAL (curhat, tanya rumus Excel, tips hidup, tebak-tebakan, dll).\n"
                        + "2. Jawablah secara santai, luwes, bijak, dan membantu tanpa terikat data gudang.\n"
                        + "3. Jangan mengucapkan 'Salam kenal' berulang-ulang."
                    )

                with st.spinner("Memproses..."):
                    bot_reply = None
                    last_err = "Gagal memproses pesan."

                    messages_payload = [{"role": "system", "content": system_prompt}]
                    for msg in st.session_state.messages[-6:]:
                        messages_payload.append({"role": msg["role"], "content": msg["content"]})

                    PREFERRED_MODELS = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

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
                                        temperature=0.1 if mode_pilihan == "📦 Tanya Operasional" else 0.5,
                                        max_tokens=600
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
    st.chat_input("🔒 Akses Dikunci: Masukkan NIK resmi di sidebar terlebih dahulu...", disabled=True)
