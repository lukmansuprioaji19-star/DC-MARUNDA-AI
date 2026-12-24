import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from groq import Groq
import requests
import json
import math
import re
import html
import io
import base64
import difflib
import random
import hashlib
import inspect
import xml.etree.ElementTree as ET
from urllib.parse import quote
from datetime import datetime, timezone, timedelta

import error_picking as ep

try:
    from PIL import Image
    HAS_PIL = True
except Exception:
    HAS_PIL = False

# Deteksi fitur native Streamlit
_CHAT_INPUT_PARAMS = inspect.signature(st.chat_input).parameters
SUPPORTS_CHAT_ACCEPT_FILE = "accept_file" in _CHAT_INPUT_PARAMS
SUPPORTS_CHAT_ACCEPT_AUDIO = "accept_audio" in _CHAT_INPUT_PARAMS
SUPPORTS_AUDIO_INPUT = hasattr(st, "audio_input")
SUPPORTS_SEGMENTED = hasattr(st, "segmented_control")

# 1. Konfigurasi Halaman
st.set_page_config(
    page_title="DC Marunda AI",
    page_icon="logo.png",
    layout="centered"
)

# 2. Daftar Tab Operasional Inti
CORE_OPERATIONAL_TABS = [
    "MID",
    "IDENTITAS",
    "KPI",
    "PENCAPAIAN",
    "T-CODE",
    "ERROR PICKING",
]

DEFAULT_TAB_DESCRIPTIONS = {
    "mid": "Master barang, kode MID, deskripsi produk, MG2, PCS INBOX, isi dalam box, Shelf Life, batas 75% Terima MT, ED / expired",
    "identitas": "Direktori karyawan internal, NIK, nama, job/jabatan, jadwal masuk shift, tempat tanggal lahir, ulang tahun, kontak kerja",
    "kpi": "Indikator performa gudang DC Marunda, target dan realisasi KPI, WHU, OFR",
    "pencapaian": "Produktivitas karyawan mingguan, Week 1 sampai Week 5 average Qty BOX",
    "t-code": "Panduan transaksi SAP Fiori, Tcode, langkah Cycle Count, Reservasi, Picking Marketing, Wavepick, Running SPKB, Adjustment",
    "error picking": "Catatan kesalahan picking, kurang picking, lebih picking, tertukar item, wavepick, picker, checker, zona",
}

RESTRICTED_TABS_LOWER = {
    "insentif",
    "data bi insentif",
    "log_chat",
    "warehouse damage",
    "daftar_tabel",
}

# =========================================================================
# GENERATOR AVATAR 3D BERGERAK (ANIMATED 3D SVG)
# =========================================================================
@st.cache_data(show_spinner=False)
def get_3d_avatars_base64():
    ai_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
      <defs>
        <radialGradient id="bgGlow" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stop-color="#fff1f2"/>
          <stop offset="55%" stop-color="#ffe4e6"/>
          <stop offset="100%" stop-color="#fecdd3"/>
        </radialGradient>
        <radialGradient id="head3d" cx="32%" cy="28%" r="68%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="55%" stop-color="#e2e8f0"/>
          <stop offset="100%" stop-color="#94a3b8"/>
        </radialGradient>
        <linearGradient id="visor3d" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#1e293b"/>
          <stop offset="100%" stop-color="#090d16"/>
        </linearGradient>
        <radialGradient id="crimson3d" cx="35%" cy="35%" r="65%">
          <stop offset="0%" stop-color="#ff4d6d"/>
          <stop offset="100%" stop-color="#c8102e"/>
        </radialGradient>
      </defs>
      <circle cx="32" cy="32" r="30" fill="url(#bgGlow)" stroke="#fda4af" stroke-width="1.5"/>
      <ellipse cx="32" cy="32" rx="27" ry="11" fill="none" stroke="#c8102e" stroke-opacity="0.28" stroke-width="1.4" stroke-dasharray="6 4">
        <animateTransform attributeName="transform" type="rotate" from="0 32 32" to="360 32 32" dur="7s" repeatCount="indefinite"/>
      </ellipse>
      <ellipse cx="32" cy="54" rx="14" ry="3.2" fill="#0f172a" opacity="0.16">
        <animate attributeName="rx" values="12;15;12" dur="2.4s" repeatCount="indefinite"/>
      </ellipse>
      <g>
        <animateTransform attributeName="transform" type="translate" values="0,-1.8; 0,1.6; 0,-1.8" dur="2.4s" repeatCount="indefinite"/>
        <line x1="32" y1="14" x2="32" y2="8" stroke="#64748b" stroke-width="2.4" stroke-linecap="round"/>
        <circle cx="32" cy="7.5" r="3.2" fill="url(#crimson3d)">
          <animate attributeName="r" values="2.8;4.1;2.8" dur="1.5s" repeatCount="indefinite"/>
        </circle>
        <rect x="11" y="27" width="4.5" height="11" rx="2.2" fill="url(#crimson3d)"/>
        <rect x="48.5" y="27" width="4.5" height="11" rx="2.2" fill="url(#crimson3d)"/>
        <rect x="14" y="15" width="36" height="31" rx="14" fill="url(#head3d)" stroke="#cbd5e1" stroke-width="1"/>
        <ellipse cx="26" cy="19.5" rx="9" ry="3" fill="#ffffff" opacity="0.75"/>
        <rect x="18.5" y="22.5" width="27" height="15.5" rx="7.5" fill="url(#visor3d)" stroke="#334155" stroke-width="1"/>
        <ellipse cx="26" cy="30" rx="3.1" ry="3.3" fill="#38bdf8">
          <animate attributeName="ry" values="3.3;3.3;0.35;3.3;3.3" keyTimes="0;0.46;0.5;0.54;1" dur="3.6s" repeatCount="indefinite"/>
        </ellipse>
        <ellipse cx="38" cy="30" rx="3.1" ry="3.3" fill="#38bdf8">
          <animate attributeName="ry" values="3.3;3.3;0.35;3.3;3.3" keyTimes="0;0.46;0.5;0.54;1" dur="3.6s" repeatCount="indefinite"/>
        </ellipse>
        <circle cx="25" cy="28.8" r="1" fill="#ffffff"/>
        <circle cx="37" cy="28.8" r="1" fill="#ffffff"/>
        <path d="M 28.5 34.2 Q 32 36.6 35.5 34.2" fill="none" stroke="#38bdf8" stroke-width="1.6" stroke-linecap="round"/>
      </g>
    </svg>
    """.strip()

    user_svg = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
      <defs>
        <radialGradient id="uBg" cx="32%" cy="28%" r="72%">
          <stop offset="0%" stop-color="#3b82f6"/>
          <stop offset="55%" stop-color="#1d4ed8"/>
          <stop offset="100%" stop-color="#1e3a8a"/>
        </radialGradient>
        <radialGradient id="uHead" cx="35%" cy="30%" r="68%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="70%" stop-color="#e2e8f0"/>
          <stop offset="100%" stop-color="#cbd5e1"/>
        </radialGradient>
      </defs>
      <circle cx="32" cy="32" r="30" fill="url(#uBg)" stroke="#93c5fd" stroke-width="1.5"/>
      <ellipse cx="24" cy="14" rx="11" ry="4.5" fill="#ffffff" opacity="0.22" transform="rotate(-18 24 14)"/>
      <g>
        <animateTransform attributeName="transform" type="translate" values="0,-0.8; 0,0.8; 0,-0.8" dur="3s" repeatCount="indefinite"/>
        <circle cx="32" cy="24.5" r="9.5" fill="url(#uHead)"/>
        <path d="M 16 50 C 16 39.5, 48 39.5, 48 50 Z" fill="url(#uHead)"/>
      </g>
    </svg>
    """.strip()

    ai_b64 = base64.b64encode(ai_svg.encode("utf-8")).decode("utf-8")
    user_b64 = base64.b64encode(user_svg.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{ai_b64}", f"data:image/svg+xml;base64,{user_b64}"

AI_AVATAR_URI, USER_AVATAR_URI = get_3d_avatars_base64()

# 3. Inject CSS: Kunci Warna Terang di HP, Lebar Simetris 780px, 4 Tab Rapi, & Avatar 3D
st.markdown(
    f"""
    <head>
        <title>DC Marunda AI</title>
        <meta name='color-scheme' content='light only'>
        <meta name='supported-color-schemes' content='light'>
        <meta name='apple-mobile-web-app-title' content='DC Marunda AI'>
        <meta name='application-name' content='DC Marunda AI'>
        <link rel='icon' type='image/png' href='logo.png'>
        <link rel='apple-touch-icon' href='logo.png'>
    </head>
    <style>
        /* KUNCI TEMA TERANG KONSISTEN DI HP (ANDROID/IOS) & PC */
        :root, html, body, .stApp {{
            color-scheme: light only !important;
            --primary-color: #c8102e !important;
            --background-color: #f4f7fa !important;
            --secondary-background-color: #ffffff !important;
            --text-color: #0f172a !important;
            background-color: #f4f7fa !important;
            color: #0f172a !important;
        }}
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        .main {{
            background-color: #f4f7fa !important;
            color: #0f172a !important;
        }}
        header[data-testid="stHeader"] {{
            background-color: rgba(244, 247, 250, 0.92) !important;
            backdrop-filter: blur(6px);
            z-index: 999 !important;
        }}
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div {{
            background-color: #ffffff !important;
            color: #0f172a !important;
            border-right: 1px solid #e2e8f0 !important;
        }}
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {{
            color: #0f172a !important;
        }}

        /* KUNCI LEBAR SIMETRIS 780PX */
        [data-testid="stMainBlockContainer"],
        .main .block-container {{
            max-width: 780px !important;
            margin-left: auto !important;
            margin-right: auto !important;
            padding-top: 2.6rem !important;
            padding-bottom: 5.5rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }}
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div {{
            background-color: #f4f7fa !important;
        }}
        [data-testid="stBottomBlockContainer"] {{
            max-width: 780px !important;
            margin-left: auto !important;
            margin-right: auto !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }}
        [data-testid="stChatInput"] {{
            background-color: #ffffff !important;
            border: 1px solid #cbd5e1 !important;
            border-radius: 22px !important;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06) !important;
        }}
        [data-testid="stChatInput"] textarea {{
            color: #0f172a !important;
            background-color: transparent !important;
        }}

        /* STICKY TOP HEADER & 4 TAB MENU PROPORSIONAL DI HP */
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) {{
            position: sticky !important;
            top: 2.7rem !important;
            z-index: 990 !important;
            width: 100% !important;
            background: rgba(255, 255, 255, 0.97) !important;
            backdrop-filter: blur(10px);
            padding: 0.5rem 0.7rem 0.55rem 0.7rem !important;
            margin-bottom: 0.65rem !important;
            border-radius: 14px !important;
            border: 1px solid #e2e8f0 !important;
            border-top: 3px solid #c8102e !important;
            box-shadow: 0 6px 18px -8px rgba(15, 23, 42, 0.12) !important;
        }}
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) [data-testid="stBaseButton-segmented_control"],
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) button[kind="segmented_control"] {{
            font-size: 0.8rem !important;
            padding: 0.28rem 0.55rem !important;
        }}

        /* AVATAR 3D BERGERAK */
        @keyframes dcFloatAvatar {{
            0%, 100% {{ transform: translateY(0px); }}
            50% {{ transform: translateY(-2.5px); }}
        }}
        [data-testid="stChatMessageAvatarAssistant"] {{
            background: url("{AI_AVATAR_URI}") center/cover no-repeat !important;
            background-color: transparent !important;
            width: 40px !important;
            height: 40px !important;
            min-width: 40px !important;
            border-radius: 50% !important;
            box-shadow: 0 5px 12px rgba(200, 16, 46, 0.22) !important;
            animation: dcFloatAvatar 2.8s ease-in-out infinite !important;
        }}
        [data-testid="stChatMessageAvatarAssistant"] svg {{
            display: none !important;
        }}
        [data-testid="stChatMessageAvatarUser"] {{
            background: url("{USER_AVATAR_URI}") center/cover no-repeat !important;
            background-color: transparent !important;
            width: 38px !important;
            height: 38px !important;
            min-width: 38px !important;
            border-radius: 50% !important;
            box-shadow: 0 4px 10px rgba(29, 78, 216, 0.22) !important;
        }}
        [data-testid="stChatMessageAvatarUser"] svg {{
            display: none !important;
        }}

        /* BALON CHAT RAPI & TABEL ANTI-MELEBAR */
        [data-testid="stChatMessage"] {{
            background-color: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 16px !important;
            padding: 0.8rem 1rem !important;
            margin-bottom: 0.55rem !important;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03) !important;
            color: #0f172a !important;
        }}
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li,
        [data-testid="stChatMessage"] td,
        [data-testid="stChatMessage"] th,
        [data-testid="stChatMessage"] h1,
        [data-testid="stChatMessage"] h2,
        [data-testid="stChatMessage"] h3,
        [data-testid="stChatMessage"] h4 {{
            color: #0f172a !important;
        }}
        [data-testid="stChatMessage"] table {{
            display: block !important;
            max-width: 100% !important;
            overflow-x: auto !important;
            border-collapse: collapse !important;
            font-size: 0.86rem !important;
        }}
        [data-testid="stChatMessage"] th {{
            background-color: #f8fafc !important;
            border-bottom: 2px solid #cbd5e1 !important;
            padding: 6px 10px !important;
            white-space: nowrap !important;
        }}
        [data-testid="stChatMessage"] td {{
            border-bottom: 1px solid #e2e8f0 !important;
            padding: 6px 10px !important;
        }}

        /* KARTU LOADING ANIMASI SUARA ("Baik, saya cek sebentar...") */
        .dc-talking-loader {{
            display: flex;
            align-items: center;
            gap: 12px;
            background: #ffffff;
            border: 1px solid #fecdd3;
            border-left: 4px solid #c8102e;
            border-radius: 16px;
            padding: 10px 14px;
            margin: 6px 0;
            box-shadow: 0 4px 14px rgba(200, 16, 46, 0.08);
        }}
        .dc-talking-loader img {{
            width: 40px;
            height: 40px;
            border-radius: 50%;
            flex-shrink: 0;
        }}
        .dc-wave-bars {{
            display: inline-flex;
            align-items: center;
            gap: 3px;
            height: 16px;
            margin-right: 6px;
        }}
        .dc-wave-bars span {{
            display: inline-block;
            width: 3px;
            background: #c8102e;
            border-radius: 3px;
            animation: dcWave 0.9s ease-in-out infinite;
        }}
        .dc-wave-bars span:nth-child(1) {{ height: 6px; animation-delay: 0.0s; }}
        .dc-wave-bars span:nth-child(2) {{ height: 14px; animation-delay: 0.15s; }}
        .dc-wave-bars span:nth-child(3) {{ height: 10px; animation-delay: 0.3s; }}
        .dc-wave-bars span:nth-child(4) {{ height: 16px; animation-delay: 0.45s; }}
        @keyframes dcWave {{
            0%, 100% {{ transform: scaleY(0.45); opacity: 0.6; }}
            50% {{ transform: scaleY(1.1); opacity: 1; }}
        }}

        /* Sembunyikan penanda anchor */
        div[data-testid="stElementContainer"]:has(#dc-sticky-start),
        div[data-testid="stElementContainer"]:has(#dc-sticky-end),
        div.element-container:has(#dc-sticky-start),
        div.element-container:has(#dc-sticky-end) {{
            height: 0px !important;
            min-height: 0px !important;
            margin: 0px !important;
            padding: 0px !important;
            overflow: hidden !important;
        }}

        /* Baris Header Atas */
        .dc-brand-bar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 6px;
        }}
        .dc-brand-left {{
            display: flex;
            align-items: center;
            gap: 9px;
        }}
        .dc-brand-left img {{
            width: 30px;
            height: 30px;
            border-radius: 7px;
            object-fit: contain;
            background: #ffffff;
            border: 1px solid #e2e8f0;
            padding: 2px;
        }}
        .dc-brand-name {{
            font-size: 1.08rem;
            font-weight: 800;
            color: #0f172a !important;
        }}
        .dc-voice-pill {{
            font-size: 0.72rem;
            font-weight: 700;
            color: #c8102e;
            background: #fff1f2;
            border: 1px solid #fecdd3;
            padding: 2px 9px;
            border-radius: 999px;
        }}

        /* Hero Tampilan Kosong Bersih */
        .dc-empty-state {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            min-height: 44vh;
            padding: 1.5rem 1rem;
        }}
        .dc-empty-avatar {{
            width: 74px;
            height: 74px;
            margin-bottom: 12px;
            filter: drop-shadow(0 8px 16px rgba(200, 16, 46, 0.2));
        }}
        .dc-empty-hello {{
            font-size: 1.65rem;
            font-weight: 800;
            color: #0f172a !important;
            margin-bottom: 0.25rem;
        }}
        .dc-empty-sub {{
            font-size: 0.98rem;
            font-weight: 500;
            color: #64748b !important;
        }}

        /* Metrik Utuh Tanpa Terpotong */
        div[data-testid="stMetric"] {{
            background: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 12px !important;
            padding: 10px 12px !important;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04) !important;
        }}
        div[data-testid="stMetricValue"] {{
            font-size: 1.12rem !important;
            font-weight: 800 !important;
            color: #0f172a !important;
            white-space: normal !important;
            word-break: break-word !important;
            line-height: 1.25 !important;
        }}
    </style>
    """,
    unsafe_allow_html=True
)

@st.cache_data(show_spinner=False)
def get_logo_base64(path="logo.png"):
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception:
        return ""

# 4. Ambil Secrets
raw_keys = [
    str(st.secrets.get("GROQ_API_KEY", "")).strip(),
    str(st.secrets.get("GROQ_API_KEY_1", "")).strip(),
    str(st.secrets.get("GROQ_API_KEY_2", "")).strip(),
    str(st.secrets.get("GROQ_API_KEY_3", "")).strip(),
]
ACTIVE_KEYS = list(dict.fromkeys([k for k in raw_keys if k]))
LOG_WEBHOOK_URL = str(st.secrets.get("LOG_WEBHOOK_URL", "")).strip()
HF_TOKEN = str(st.secrets.get("HF_TOKEN", "")).strip()
GEMINI_API_KEY = str(st.secrets.get("GEMINI_API_KEY", "")).strip()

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

def clean_llm_output(raw_text):
    if not raw_text:
        return ""
    cleaned = re.sub(r'<think>.*?</think>', '', str(raw_text), flags=re.DOTALL)
    cleaned = re.sub(r'<think>.*$', '', cleaned, flags=re.DOTALL)
    return cleaned.strip()

# =========================================================================
# ENGINE NGOBROL SUARA DUA ARAH (REAL-TIME VOICE & TOMBOL PUTAR ULANG)
# =========================================================================
def build_natural_speech_text(markdown_text):
    if not markdown_text:
        return ""
    txt = re.sub(r'```.*?```', ' ', str(markdown_text), flags=re.DOTALL)
    non_table_lines = []
    for ln in txt.splitlines():
        s = ln.strip()
        if s.startswith("|") or re.match(r'^[\-\|:\s]+$', s):
            continue
        non_table_lines.append(s)
    clean_p = " ".join(non_table_lines)
    clean_p = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', clean_p)
    clean_p = re.sub(r'[#*`|_~>•]+', ' ', clean_p)
    clean_p = re.sub(r'\bRp\.?\s*([0-9][0-9\.,]*)', r'\1 rupiah', clean_p)
    clean_p = re.sub(r'\s+', ' ', clean_p).strip()
    if len(clean_p) > 420:
        cut = clean_p[:420]
        last_dot = max(cut.rfind("."), cut.rfind("!"), cut.rfind("?"))
        clean_p = cut[:last_dot + 1] if last_dot > 120 else cut
    return clean_p

def speak_immediately_js(spoken_text):
    if not spoken_text:
        return
    js_txt = json.dumps(spoken_text)
    nonce = random.randint(10000, 99999)
    components.html(
        f"""
        <script>
        (function() {{
            const text = {js_txt};
            const synth = window.parent.speechSynthesis || window.speechSynthesis;
            if (!synth || !text) return;
            function runSpeak() {{
                try {{
                    synth.cancel();
                    const u = new SpeechSynthesisUtterance(text);
                    u.lang = 'id-ID';
                    u.rate = 1.03;
                    u.pitch = 1.02;
                    const voices = synth.getVoices() || [];
                    const idVoice = voices.find(v => v.lang && v.lang.toLowerCase().includes('id') && v.name.toLowerCase().includes('google'))
                                 || voices.find(v => v.lang && v.lang.toLowerCase().includes('id'));
                    if (idVoice) u.voice = idVoice;
                    synth.speak(u);
                }} catch (err) {{}}
            }}
            if ((synth.getVoices() || []).length > 0) {{
                runSpeak();
            }} else {{
                synth.onvoiceschanged = function() {{ runSpeak(); synth.onvoiceschanged = null; }};
                setTimeout(runSpeak, 180);
            }}
        }})(); // {nonce}
        </script>
        """,
        height=0
    )

def render_mini_voice_player(markdown_text, btn_id):
    spoken = build_natural_speech_text(markdown_text)
    if not spoken:
        return
    js_txt = json.dumps(spoken)
    components.html(
        f"""
        <style>
          body {{ margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
          .vbtn {{
            display: inline-flex; align-items: center; gap: 5px;
            background: #f8fafc; color: #475569; border: 1px solid #e2e8f0;
            border-radius: 999px; padding: 3px 11px; font-size: 11.5px; font-weight: 600;
            cursor: pointer; transition: all 0.15s ease;
          }}
          .vbtn:hover {{ background: #fff1f2; color: #c8102e; border-color: #fecdd3; }}
        </style>
        <button id="b_{btn_id}" class="vbtn" onclick="toggleSpeak()">🔊 Dengarkan</button>
        <script>
          let playing = false;
          function toggleSpeak() {{
            const synth = window.parent.speechSynthesis || window.speechSynthesis;
            const btn = document.getElementById('b_{btn_id}');
            if (!synth) return;
            if (playing && synth.speaking) {{
              synth.cancel();
              playing = false;
              btn.innerHTML = '🔊 Dengarkan';
              return;
            }}
            synth.cancel();
            const u = new SpeechSynthesisUtterance({js_txt});
            u.lang = 'id-ID';
            u.rate = 1.03;
            const voices = synth.getVoices() || [];
            const idV = voices.find(v => v.lang && v.lang.toLowerCase().includes('id') && v.name.toLowerCase().includes('google'))
                     || voices.find(v => v.lang && v.lang.toLowerCase().includes('id'));
            if (idV) u.voice = idV;
            u.onend = () => {{ playing = false; btn.innerHTML = '🔊 Dengarkan'; }};
            u.onerror = () => {{ playing = false; btn.innerHTML = '🔊 Dengarkan'; }};
            playing = true;
            btn.innerHTML = '⏹️ Berhenti';
            synth.speak(u);
          }}
        </script>
        """,
        height=30
    )

def transcribe_voice_input(audio_bytes, active_groq_keys, filename="suara.wav", mime_type="audio/wav"):
    if not audio_bytes or len(audio_bytes) < 1000:
        return None, "Suara terlalu pendek."

    vocab_hint = (
        "DC Marunda, MID, MG2, PCS INBOX, Shelf Life, Terima MT, Warehouse Damage, "
        "Error Picking, Kurang Picking, Lebih Picking, Tertukar Item, Checker, Zero Error, "
        "Inbound, Handling, Outbound, Hama, SKR, T-Code, SAP Fiori, Wavepick, SPKB, "
        "KPI, WHU, OFR, Insentif, Pencapaian, Zone A, Eceran, Mama Lemon, Soklin, Sedaap."
    )
    safe_fname = filename if filename else "suara.wav"
    safe_mime = mime_type if mime_type else "audio/wav"

    for api_key in active_groq_keys:
        try:
            client = Groq(api_key=api_key)
            for w_model in ["whisper-large-v3-turbo", "whisper-large-v3"]:
                try:
                    trans = client.audio.transcriptions.create(
                        file=(safe_fname, audio_bytes),
                        model=w_model,
                        language="id",
                        prompt=vocab_hint,
                        temperature=0.0
                    )
                    txt = str(getattr(trans, "text", "")).strip()
                    if txt:
                        return txt, None
                except Exception:
                    continue
        except Exception:
            continue

    if GEMINI_API_KEY:
        b64_aud = base64.b64encode(audio_bytes).decode("utf-8")
        aud_prompt = (
            "Transkripsikan rekaman suara Bahasa Indonesia ini menjadi teks kalimat apa adanya secara akurat. "
            f"Konteks istilah: {vocab_hint} "
            "Kembalikan HANYA teks hasil ucapan pengguna tanpa tanda kutip."
        )
        for g_mdl in get_safe_gemini_models(GEMINI_API_KEY)[:3]:
            try:
                g_url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
                g_resp = requests.post(
                    g_url,
                    json={
                        "contents": [{
                            "role": "user",
                            "parts": [
                                {"text": aud_prompt},
                                {"inlineData": {"mimeType": safe_mime, "data": b64_aud}}
                            ]
                        }],
                        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 500}
                    },
                    timeout=22
                )
                if g_resp.status_code == 200:
                    cands = g_resp.json().get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        ans = clean_llm_output(" ".join(p.get("text", "") for p in parts)).strip('"').strip("'")
                        if ans:
                            return ans, None
            except Exception:
                continue

    return None, "Suara belum terdengar jelas."

# =========================================================================
# ENGINE AI CORE & AUTO-DISCOVERY
# =========================================================================
@st.cache_data(ttl=600, show_spinner=False)
def discover_gemini_models(api_key):
    if not api_key:
        return []
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    resp = requests.get(url, timeout=10)
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}")
    data = resp.json()

    skip_tags = [
        "embedding", "aqa", "imagen", "veo", "tts", "audio",
        "live", "robotics", "computer-use", "image-generation", "-image"
    ]
    available = []
    for m in data.get("models", []):
        m_name = str(m.get("name", ""))
        methods = m.get("supportedGenerationMethods", [])
        if "generateContent" in methods and "gemini" in m_name.lower():
            if not any(sk in m_name.lower() for sk in skip_tags):
                available.append(m_name)

    preferred_order = [
        "models/gemini-2.5-flash",
        "models/gemini-2.5-flash-lite",
        "models/gemini-3-flash-preview",
        "models/gemini-flash-latest",
        "models/gemini-2.0-flash",
        "models/gemini-2.0-flash-lite",
        "models/gemini-2.5-pro",
    ]
    ordered = [p for p in preferred_order if p in available]
    for av in available:
        if av not in ordered:
            ordered.append(av)
    return ordered

def get_safe_gemini_models(api_key):
    try:
        discovered = discover_gemini_models(api_key)
        if discovered:
            return discovered
    except Exception:
        pass
    return [
        "models/gemini-2.5-flash",
        "models/gemini-2.5-flash-lite",
        "models/gemini-flash-latest",
        "models/gemini-2.0-flash",
    ]

def build_gemini_contents(history_msgs, current_user_query):
    cleaned = []
    for m in history_msgs[-6:]:
        r_g = "user" if m.get("role") == "user" else "model"
        t_g = str(m.get("raw_query") or m.get("content", "")).strip()
        if not t_g:
            continue
        if not cleaned and r_g == "model":
            continue
        if cleaned and cleaned[-1]["role"] == r_g:
            cleaned[-1]["parts"][0]["text"] += "\n" + t_g
        else:
            cleaned.append({"role": r_g, "parts": [{"text": t_g}]})

    if not cleaned or cleaned[-1]["role"] != "user":
        cleaned.append({"role": "user", "parts": [{"text": str(current_user_query)}]})
    return cleaned

# =========================================================================
# ENGINE REFERENSI UMUM, VISION, & PEMBUAT GAMBAR
# =========================================================================
def search_wikipedia_summary(query_str):
    results = []
    headers = {"User-Agent": "DCMarundaAI/6.0 (Warehouse Assistant; Indonesia)"}
    clean_q = re.sub(r'\b(saya|mau|tanya|soal|tentang|dong|siapa|apa|itu|terbaru|boming)\b', ' ', query_str, flags=re.I)
    clean_q = re.sub(r'\s+', ' ', clean_q).strip() or query_str
    for lang in ["id", "en"]:
        if results:
            break
        api_url = f"https://{lang}.wikipedia.org/w/api.php"
        try:
            s_resp = requests.get(
                api_url,
                params={"action": "query", "list": "search", "srsearch": clean_q, "srlimit": 2, "format": "json"},
                headers=headers,
                timeout=4.5
            )
            if s_resp.status_code != 200:
                continue
            for hit in s_resp.json().get("query", {}).get("search", [])[:2]:
                title = hit.get("title", "")
                if not title:
                    continue
                ex_resp = requests.get(
                    api_url,
                    params={"action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "format": "json"},
                    headers=headers,
                    timeout=5
                )
                for _, pdata in ex_resp.json().get("query", {}).get("pages", {}).items():
                    full_txt = str(pdata.get("extract", "")).strip()
                    if full_txt:
                        results.append({
                            "title": title,
                            "snippet": full_txt[:2200],
                            "url": f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
                        })
        except Exception:
            continue
    return results

def search_news_rss_id(query_str, max_items=5):
    results = []
    clean_q = re.sub(r'\b(saya|mau|tanya|soal|tentang|dong|tolong)\b', ' ', query_str, flags=re.I)
    clean_q = re.sub(r'\s+', ' ', clean_q).strip() or query_str
    try:
        rss_url = f"https://news.google.com/rss/search?q={quote(clean_q)}&hl=id&gl=ID&ceid=ID:id"
        resp = requests.get(rss_url, timeout=4.5)
        if resp.status_code == 200 and resp.text:
            root = ET.fromstring(resp.content)
            for item in root.findall(".//item")[:max_items]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                if title:
                    results.append({
                        "title": title,
                        "snippet": f"[{pub_date}] {title}",
                        "url": link
                    })
    except Exception:
        pass
    return results

def ask_dc_marunda_general_ai(user_query, history_msgs, user_nama):
    if not GEMINI_API_KEY:
        return None, [], "Kunci AI belum diset"

    wib_today = datetime.now(timezone(timedelta(hours=7))).strftime("%d %B %Y")
    gemini_models = get_safe_gemini_models(GEMINI_API_KEY)
    contents = build_gemini_contents(history_msgs, user_query)
    last_err = ""

    base_sys = (
        f"Kamu adalah DC Marunda AI, asisten cerdas resmi DC Marunda (sedang mengobrol dengan {user_nama}). "
        "Jangan menyebut dirimu Gemini, Google, Llama, atau Groq. "
        f"Tanggal hari ini: {wib_today}. "
        "GAYA JAWABAN NGOBROL & RINGKAS: Awali jawaban dengan 1-2 kalimat lisan yang hangat, natural, dan langsung menjawab inti pertanyaan (enak didengar saat dibacakan suara), "
        "lalu berikan poin-poin rapi seperlunya saja agar tidak terlalu panjang memenuhi layar HP. Jangan mengarang fakta palsu."
    )

    for g_mdl in gemini_models[:3]:
        url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": base_sys}]},
            "contents": contents,
            "tools": [{"googleSearch": {}}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 3000}
        }
        try:
            resp = requests.post(url, json=payload, timeout=25)
            if resp.status_code == 200:
                cands = resp.json().get("candidates", [])
                if cands:
                    parts = cands[0].get("content", {}).get("parts", [])
                    ans_text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    if ans_text:
                        g_sources = []
                        g_meta = cands[0].get("groundingMetadata", {})
                        for chunk in g_meta.get("groundingChunks", []):
                            web_info = chunk.get("web", {})
                            if web_info.get("title") or web_info.get("uri"):
                                g_sources.append({
                                    "title": web_info.get("title", "Referensi"),
                                    "url": web_info.get("uri", "")
                                })
                        return clean_llm_output(ans_text), g_sources, None
            else:
                last_err = f"HTTP {resp.status_code}"
        except Exception as e:
            last_err = str(e)

    refs = search_wikipedia_summary(user_query) + search_news_rss_id(user_query)
    ref_txt = "\n".join(f"- {r['title']}: {r['snippet']}" for r in refs[:7])
    sys_fb = base_sys + (f"\n\nReferensi Terkini:\n{ref_txt}" if ref_txt else "")

    for g_mdl in gemini_models[:4]:
        url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": sys_fb}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 3000}
        }
        try:
            resp = requests.post(url, json=payload, timeout=24)
            if resp.status_code == 200:
                cands = resp.json().get("candidates", [])
                if cands:
                    parts = cands[0].get("content", {}).get("parts", [])
                    ans_text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    if ans_text:
                        return clean_llm_output(ans_text), refs[:5], None
        except Exception as e:
            last_err = str(e)

    return None, [], last_err

def ask_dc_marunda_operational_backup(system_prompt_ops, history_msgs, user_query):
    if not GEMINI_API_KEY:
        return None
    gemini_models = get_safe_gemini_models(GEMINI_API_KEY)
    contents = build_gemini_contents(history_msgs, user_query)
    for g_mdl in gemini_models[:3]:
        url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt_ops}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.05, "maxOutputTokens": 3000}
        }
        try:
            resp = requests.post(url, json=payload, timeout=24)
            if resp.status_code == 200:
                cands = resp.json().get("candidates", [])
                if cands:
                    parts = cands[0].get("content", {}).get("parts", [])
                    ans = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    if ans:
                        return clean_llm_output(ans)
        except Exception:
            continue
    return None

def prepare_image_for_vision(raw_bytes):
    if not raw_bytes:
        return None, None
    if HAS_PIL:
        try:
            img = Image.open(io.BytesIO(raw_bytes))
            if img.mode in ("RGBA", "P", "LA"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                bg.paste(img, mask=img.split()[-1] if "A" in img.mode else None)
                img = bg
            elif img.mode != "RGB":
                img = img.convert("RGB")
            img.thumbnail((1280, 1280))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85)
            jpeg_bytes = buf.getvalue()
            return jpeg_bytes, base64.b64encode(jpeg_bytes).decode("utf-8")
        except Exception:
            pass
    return raw_bytes, base64.b64encode(raw_bytes).decode("utf-8")

def analyze_image_multimodal(prompt_text, img_b64, user_nama, active_keys, custom_instruction=None):
    user_q = prompt_text.strip() if prompt_text.strip() else "Tolong jelaskan isi foto ini secara ringkas dan akurat."
    instruction = custom_instruction or (
        f"Kamu adalah DC Marunda AI (sedang mengobrol dengan {user_nama}). Jangan menyebut dirimu Gemini atau Google. "
        "Awali jawaban dengan 1-2 kalimat lisan yang langsung menjawab inti foto secara natural, lalu rincikan poin pentingnya secara ringkas dan tuntas. "
        "Jika menghitung jumlah orang/barang, sebutkan jumlah totalnya di kalimat pertama.\n\n"
        f"Pertanyaan pengguna: {user_q}"
    )

    if GEMINI_API_KEY:
        for g_mdl in get_safe_gemini_models(GEMINI_API_KEY)[:4]:
            try:
                g_url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
                g_payload = {
                    "contents": [{
                        "role": "user",
                        "parts": [
                            {"text": instruction},
                            {"inlineData": {"mimeType": "image/jpeg", "data": img_b64}}
                        ]
                    }],
                    "generationConfig": {"temperature": 0.15, "maxOutputTokens": 3500}
                }
                g_resp = requests.post(g_url, json=g_payload, timeout=28)
                if g_resp.status_code == 200:
                    cands = g_resp.json().get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        ans = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                        if ans:
                            return clean_llm_output(ans), None
            except Exception:
                continue

    for api_key in active_keys:
        try:
            client = Groq(api_key=api_key)
            avail = [m.id for m in client.models.list().data]
            targets = [
                m_id for m_id in avail
                if "guard" not in m_id.lower()
                and any(tag in m_id.lower() for tag in ["vision", "-vl", "pixtral", "llama-4"])
            ]
            for mdl in targets:
                try:
                    comp = client.chat.completions.create(
                        model=mdl,
                        messages=[{
                            "role": "user",
                            "content": [
                                {"type": "text", "text": instruction},
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                            ]
                        }],
                        temperature=0.15,
                        max_tokens=1400
                    )
                    ans = clean_llm_output(comp.choices[0].message.content)
                    if ans:
                        return ans, None
                except Exception:
                    continue
        except Exception:
            continue

    return None, "Layanan pengamat gambar sedang sibuk, silakan coba sesaat lagi."

def extract_operational_clues_from_image(img_b64, user_query, user_nama, active_keys):
    clue_prompt = (
        "Amati foto operasional gudang ini. Ekstrak kode angka MID (4-8 digit), nama produk/brand, gramasi, MG2, T-Code SAP, atau teks utama.\n"
        "Kembalikan JSON satu baris:\n"
        '{"search_keywords": "kata kunci utama maksimal 6 kata", '
        '"visual_reading": "ringkasan teks dan angka yang terlihat nyata di foto"}\n'
        f"Pertanyaan: {user_query}"
    )
    raw_vis, err = analyze_image_multimodal(user_query, img_b64, user_nama, active_keys, custom_instruction=clue_prompt)
    if not raw_vis:
        return "", "", err

    m_json = re.search(r'\{.*\}', raw_vis, re.DOTALL)
    if m_json:
        try:
            parsed = json.loads(m_json.group(0))
            return str(parsed.get("search_keywords", "")).strip(), str(parsed.get("visual_reading", "")).strip(), None
        except Exception:
            pass
    return "", raw_vis, None

def is_image_generation_intent(query_str, has_attached_image=False):
    if has_attached_image:
        return False
    q = str(query_str).lower().strip()
    pattern = (
        r'\b(buat(?:kan)?|bikin(?:in|kan)?|lukis(?:kan)?|gambar(?:in|kan)|desain(?:kan)?|ciptakan|generate)\b'
        r'.{0,25}'
        r'\b(gambar|foto|ilustrasi|poster|lukisan|sketsa|karikatur|kartun|logo|wallpaper|animasi)\b'
    )
    return bool(re.search(pattern, q))

def craft_image_prompt_smart(user_request, active_keys):
    sys_msg = (
        "Translate and enhance the user's Indonesian image request into a vivid English visual prompt (max 45 words). "
        "Output ONLY the English prompt."
    )
    if GEMINI_API_KEY:
        for g_mdl in get_safe_gemini_models(GEMINI_API_KEY)[:2]:
            try:
                g_url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
                g_resp = requests.post(
                    g_url,
                    json={
                        "systemInstruction": {"parts": [{"text": sys_msg}]},
                        "contents": [{"role": "user", "parts": [{"text": user_request}]}],
                        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 300}
                    },
                    timeout=12
                )
                if g_resp.status_code == 200:
                    cands = g_resp.json().get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        ans = clean_llm_output(" ".join(p.get("text", "") for p in parts)).strip('"').strip("'")
                        if ans and len(ans) > 5:
                            return ans
            except Exception:
                continue

    for api_key in active_keys:
        try:
            client = Groq(api_key=api_key)
            comp = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": user_request}],
                temperature=0.35,
                max_tokens=130
            )
            ans = clean_llm_output(comp.choices[0].message.content).strip('"').strip("'")
            if ans:
                return ans
        except Exception:
            continue
    return user_request

def generate_free_ai_image(en_prompt):
    seed = random.randint(1000, 999999)
    if HF_TOKEN:
        try:
            hf_resp = requests.post(
                "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
                headers={"Authorization": f"Bearer {HF_TOKEN}"},
                json={"inputs": en_prompt},
                timeout=35
            )
            if hf_resp.status_code == 200 and hf_resp.headers.get("Content-Type", "").startswith("image/"):
                return hf_resp.content, None
        except Exception:
            pass

    encoded_p = quote(en_prompt)
    for model_tag in ["flux", "turbo"]:
        try:
            url = f"https://image.pollinations.ai/prompt/{encoded_p}?width=1024&height=1024&seed={seed}&nologo=true&model={model_tag}"
            resp = requests.get(url, timeout=40)
            if resp.status_code == 200 and "image" in resp.headers.get("Content-Type", "").lower() and len(resp.content) > 4000:
                return resp.content, None
        except Exception:
            continue
    return None, "Antrean padat."

# =========================================================================
# ENGINE GOOGLE SHEET & MULTI-TABEL OPERASIONAL
# =========================================================================
def _download_csv_tab(sheet_id, tab_name=None):
    if tab_name:
        encoded_tab = quote(str(tab_name).strip())
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={encoded_tab}"
    else:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv"
    resp = requests.get(url, timeout=12)
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}")
    head_sample = resp.text[:300].lower()
    if "<!doctype html" in head_sample or "<html" in head_sample:
        raise RuntimeError("Invalid HTML response")
    df = pd.read_csv(io.StringIO(resp.text), dtype=str)
    df = df.dropna(how="all")
    df.columns = [str(col).strip() for col in df.columns]
    valid_cols = [c for c in df.columns if not (c.lower().startswith("unnamed:") and df[c].isna().all())]
    return df[valid_cols].reset_index(drop=True)

@st.cache_data(ttl=90, show_spinner=False)
def _get_first_tab_df(sheet_id):
    return _download_csv_tab(sheet_id, None)

def _is_fallback_to_first_tab(df_candidate, first_df, requested_name):
    if df_candidate.empty or first_df.empty:
        return False
    if list(df_candidate.columns) != list(first_df.columns):
        return False
    if not df_candidate.head(2).equals(first_df.head(2)):
        return False
    req_low = str(requested_name).strip().lower()
    first_col0 = first_df.columns[0].lower()
    if any(k in first_col0 for k in ["nama tab", "nama sheet", "nama tabel"]) and req_low == "daftar_tabel":
        return False
    if first_col0 == "mid" and req_low == "mid":
        return False
    return True

@st.cache_data(ttl=90, show_spinner=False)
def _fetch_sheet_from_google(sheet_id, tab_name):
    raw_name = str(tab_name).strip()
    first_df = _get_first_tab_df(sheet_id)
    smart_cap = " ".join(w.upper() if len(w) <= 3 else w.capitalize() for w in raw_name.split())
    candidates = list(dict.fromkeys([raw_name, raw_name.upper(), raw_name.title(), smart_cap]))
    for cand in candidates:
        df = _download_csv_tab(sheet_id, cand)
        if not _is_fallback_to_first_tab(df, first_df, cand):
            return df
    return pd.DataFrame()

def load_sheet_df(sheet_id, tab_name):
    backup_key = f"_backup_df_{str(tab_name).strip().lower()}"
    try:
        df = _fetch_sheet_from_google(sheet_id, tab_name)
        if not df.empty:
            st.session_state[backup_key] = df
        return df
    except Exception:
        if backup_key in st.session_state:
            return st.session_state[backup_key]
        return pd.DataFrame()

def load_identitas_df(sheet_id):
    df_id = load_sheet_df(sheet_id, "IDENTITAS")
    if df_id.empty:
        df_id = load_sheet_df(sheet_id, "INDENTITAS")
    return df_id

def get_operational_registry(sheet_id):
    tabs = list(CORE_OPERATIONAL_TABS)
    canonical_map = {t.lower(): t for t in tabs}
    descriptions = dict(DEFAULT_TAB_DESCRIPTIONS)
    extra_damage_keywords = set()

    df_reg = load_sheet_df(sheet_id, "DAFTAR_TABEL")
    if not df_reg.empty:
        first_col_lower = df_reg.columns[0].lower()
        if any(k in first_col_lower for k in ["tab", "sheet", "tabel", "nama"]):
            has_desc_col = len(df_reg.columns) > 1
            for _, row in df_reg.iterrows():
                raw_t = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
                if not raw_t or raw_t.lower() == "nan":
                    continue
                raw_desc = str(row.iloc[1]).strip() if (has_desc_col and pd.notna(row.iloc[1])) else ""
                if raw_desc.lower() == "nan":
                    raw_desc = ""
                t_low = raw_t.lower()
                if t_low == "warehouse damage":
                    for kw in re.findall(r'[a-z0-9]{2,}', raw_desc.lower()):
                        if kw not in {"tentang", "atau", "dan", "buat", "tanya", "soal"}:
                            extra_damage_keywords.add(kw)
                    continue
                if t_low in RESTRICTED_TABS_LOWER:
                    continue
                if t_low in canonical_map:
                    if raw_desc:
                        descriptions[t_low] = descriptions.get(t_low, "") + " | " + raw_desc
                else:
                    tabs.append(raw_t)
                    canonical_map[t_low] = raw_t
                    if raw_desc:
                        descriptions[t_low] = raw_desc
    return tabs, descriptions, extra_damage_keywords

def df_to_clean_table(df):
    if df.empty:
        return ""
    header = "| " + " | ".join(df.columns) + " |"
    separator = "| " + " | ".join(["---"] * len(df.columns)) + " |"
    rows = []
    for _, row in df.fillna("-").iterrows():
        rows.append("| " + " | ".join(str(val).replace("\r", "").replace("\n", " ; ").replace("|", "/") for val in row.values) + " |")
    return "\n".join([header, separator] + rows)

def validate_and_get_user(sheet_id, nik_input):
    if not nik_input or not str(nik_input).strip():
        return False, None
    clean_nik = str(nik_input).strip()
    df_identitas = load_identitas_df(sheet_id)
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
# ENGINE GRAFIK 3D EXECUTIVE LIGHT (WAREHOUSE DAMAGE)
# =========================================================================
def adjust_hex_color(hex_str, factor):
    h = str(hex_str).lstrip("#")
    if len(h) != 6:
        return "#2563eb"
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
    if n <= 6:
        slot_w, bar_w, dx, dy, lbl_angle, val_font = 96, 44, 14, 10, 0, 12
    elif n <= 14:
        slot_w, bar_w, dx, dy, lbl_angle, val_font = 54, 26, 10, 8, -30, 11
    else:
        slot_w, bar_w, dx, dy, lbl_angle, val_font = 31, 17, 7, 6, -45, 10

    left_pad, right_pad, top_pad, plot_h, bottom_pad = 66, 34, 64, 225, 92
    plot_w = max(460, n * slot_w + 20)
    svg_w = left_pad + plot_w + right_pad
    base_y = top_pad + plot_h
    svg_h = base_y + bottom_pad
    min_css_w = min(svg_w, 660) if n > 10 else 320

    max_raw = max((it["value"] for it in items), default=1.0)
    y_max = nice_axis_max(max_raw)

    defs_list, grid_list, bars_list = [], [], []
    wall_back = f'<polygon points="{left_pad + dx},{top_pad - dy} {left_pad + plot_w + dx},{top_pad - dy} {left_pad + plot_w + dx},{base_y - dy} {left_pad + dx},{base_y - dy}" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1" />'
    wall_left = f'<polygon points="{left_pad},{top_pad} {left_pad + dx},{top_pad - dy} {left_pad + dx},{base_y - dy} {left_pad},{base_y}" fill="#f1f5f9" stroke="#e2e8f0" stroke-width="1" />'
    floor_3d = f'<polygon points="{left_pad},{base_y} {left_pad + dx},{base_y - dy} {left_pad + plot_w + dx},{base_y - dy} {left_pad + plot_w},{base_y}" fill="#e2e8f0" stroke="#cbd5e1" stroke-width="1" />'

    for i in range(5):
        ratio = i / 4.0
        g_val = y_max * ratio
        gy = base_y - (plot_h * ratio)
        lbl_y = format_header_number(g_val, compact=True)
        grid_list.append(
            f'<polyline points="{left_pad},{gy:.1f} {left_pad + dx},{gy - dy:.1f} {left_pad + plot_w + dx},{gy - dy:.1f}" fill="none" stroke="#cbd5e1" stroke-dasharray="3,3" stroke-width="1" />'
            f'<text x="{left_pad - 8}" y="{gy + 4:.1f}" text-anchor="end" fill="#475569" font-size="10.5" font-weight="600" font-family="sans-serif">{html.escape(lbl_y)}</text>'
        )

    start_x = left_pad + (plot_w - n * slot_w) / 2.0
    for idx, it in enumerate(items):
        val = float(it["value"])
        h = max(3.0, (val / y_max) * plot_h) if val > 0 else 0.0
        x = start_x + idx * slot_w + (slot_w - bar_w) / 2.0
        y = base_y - h

        base_col = it.get("color", "#2563eb")
        top_col = adjust_hex_color(base_col, 1.28)
        bot_col = adjust_hex_color(base_col, 0.82)
        side_col = adjust_hex_color(base_col, 0.64)
        grad_id = f"grad_{chart_id}_{idx}"

        defs_list.append(f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{base_col}" /><stop offset="100%" stop-color="{bot_col}" /></linearGradient>')
        safe_label = html.escape(str(it["label"]), quote=True)
        safe_disp = html.escape(str(it["header_text"]), quote=True)
        safe_tip = html.escape(str(it["tooltip"]), quote=True)

        front_rect = f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="url(#{grad_id})" stroke="rgba(15,23,42,0.12)" stroke-width="0.6" />'
        top_face = f'<polygon points="{x:.1f},{y:.1f} {x + dx:.1f},{y - dy:.1f} {x + bar_w + dx:.1f},{y - dy:.1f} {x + bar_w:.1f},{y:.1f}" fill="{top_col}" stroke="rgba(15,23,42,0.12)" stroke-width="0.6" />'
        side_face = f'<polygon points="{x + bar_w:.1f},{y:.1f} {x + bar_w + dx:.1f},{y - dy:.1f} {x + bar_w + dx:.1f},{base_y - dy:.1f} {x + bar_w:.1f},{base_y:.1f}" fill="{side_col}" stroke="rgba(15,23,42,0.12)" stroke-width="0.6" />'

        hx = x + (bar_w / 2.0) + (dx * 0.55)
        hy = y - dy - 6.0
        if lbl_angle == 0:
            header_svg = f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="middle" fill="#0f172a" font-size="{val_font}" font-weight="800" font-family="sans-serif" style="paint-order:stroke;stroke:#ffffff;stroke-width:3.5px;stroke-linejoin:round;">{safe_disp}</text>'
        else:
            header_svg = f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="start" fill="#0f172a" font-size="{val_font}" font-weight="800" font-family="sans-serif" transform="rotate({lbl_angle} {hx:.1f} {hy:.1f})" style="paint-order:stroke;stroke:#ffffff;stroke-width:3.5px;stroke-linejoin:round;">{safe_disp}</text>'

        lx, ly = x + bar_w / 2.0, base_y + 15
        if n <= 6:
            x_lbl_svg = f'<text x="{lx:.1f}" y="{ly + 6:.1f}" text-anchor="middle" fill="#1e293b" font-size="11.5" font-weight="700" font-family="sans-serif">{safe_label}</text>'
        else:
            x_lbl_svg = f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" fill="#334155" font-size="10.5" font-weight="600" font-family="sans-serif" transform="rotate(-55 {lx:.1f} {ly:.1f})">{safe_label}</text>'

        bars_list.append(f'<g class="bar3d-item" data-tip="{safe_tip}">{side_face}{front_rect}{top_face}{header_svg}</g>{x_lbl_svg}')

    html_code = f"""
    <!DOCTYPE html><html><head><style>
      body {{ margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; overflow-y: hidden; }}
      .wrap3d {{ width: 100%; overflow-x: auto; padding-bottom: 4px; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05); }}
      .bar3d-item {{ cursor: pointer; transition: transform 0.18s ease, filter 0.18s ease; }}
      .bar3d-item:hover {{ transform: translateY(-4px); filter: brightness(1.08); }}
      .tip3d {{ position: fixed; display: none; pointer-events: none; z-index: 9999; background: rgba(15, 23, 42, 0.96); color: #ffffff; border: 1px solid #38bdf8; border-radius: 8px; padding: 8px 11px; font-size: 12px; line-height: 1.45; box-shadow: 0 8px 20px rgba(15,23,42,0.28); white-space: nowrap; }}
    </style></head><body>
      <div class="wrap3d">
        <svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%; min-width:{min_css_w}px; height:auto; display:block;">
          <defs>{"".join(defs_list)}</defs>{wall_back}{wall_left}{"".join(grid_list)}{floor_3d}{"".join(bars_list)}
        </svg>
      </div>
      <div id="tip" class="tip3d"></div>
      <script>
        const tip = document.getElementById('tip');
        document.querySelectorAll('.bar3d-item').forEach(el => {{
          el.addEventListener('mousemove', e => {{
            tip.innerHTML = el.getAttribute('data-tip'); tip.style.display = 'block';
            const pad = 10, r = tip.getBoundingClientRect();
            let left = e.clientX + 14, top = e.clientY - 12;
            if (left + r.width > window.innerWidth - pad) left = e.clientX - r.width - 14;
            if (top + r.height > window.innerHeight - pad) top = window.innerHeight - r.height - pad;
            tip.style.left = Math.max(pad, left) + 'px'; tip.style.top = Math.max(pad, top) + 'px';
          }});
          el.addEventListener('mouseleave', () => {{ tip.style.display = 'none'; }});
        }});
      </script>
    </body></html>
    """
    components.html(html_code, height=420)

def render_3d_pie_chart(slices_data):
    if not slices_data:
        return
    total_val = sum(float(s["value"]) for s in slices_data)
    if total_val <= 0:
        return

    cx, cy, rx, ry, depth, svg_w, svg_h = 220.0, 122.0, 152.0, 82.0, 26.0, 440, 268
    walls_svg, tops_svg, labels_svg, legend_items_html = [], [], [], []
    cur_angle = 1.5 * math.pi
    single_slice = len(slices_data) == 1

    for idx, s in enumerate(slices_data):
        val = float(s["value"])
        pct = (val / total_val) * 100.0
        span = (val / total_val) * 2.0 * math.pi
        t1 = cur_angle % (2.0 * math.pi)
        t2 = t1 + span
        cur_angle = t1 + span

        col = s["color"]
        side_col = adjust_hex_color(col, 0.62)
        top_hi = adjust_hex_color(col, 1.18)
        grad_id = f"pgrad_{idx}"

        safe_name = html.escape(str(s["label"]), quote=True)
        safe_rp = html.escape(str(s["rp_text"]), quote=True)
        safe_tip = html.escape(str(s["tooltip"]), quote=True)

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
            wall_d = f"M {x1:.2f} {y1:.2f} A {rx:.2f} {ry:.2f} 0 0 1 {x2:.2f} {y2:.2f} L {x2:.2f} {y2 + depth:.2f} A {rx:.2f} {ry:.2f} 0 0 0 {x1:.2f} {y1 + depth:.2f} Z"
            walls_svg.append(f'<path d="{wall_d}" fill="{side_col}" class="pie-part-{idx}" data-tip="{safe_tip}" />')

        defs_grad = f'<radialGradient id="{grad_id}" cx="38%" cy="35%" r="70%"><stop offset="0%" stop-color="{top_hi}" /><stop offset="100%" stop-color="{col}" /></radialGradient>'
        if single_slice or span >= 2.0 * math.pi - 1e-4:
            tops_svg.append(f'<defs>{defs_grad}</defs><ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="url(#{grad_id})" stroke="#ffffff" stroke-width="1.4" class="pie-slice pie-part-{idx}" data-tip="{safe_tip}" />')
        else:
            x1, y1 = cx + rx * math.cos(t1), cy + ry * math.sin(t1)
            x2, y2 = cx + rx * math.cos(t2), cy + ry * math.sin(t2)
            large_arc = 1 if span > math.pi else 0
            wedge_d = f"M {cx:.2f} {cy:.2f} L {x1:.2f} {y1:.2f} A {rx:.2f} {ry:.2f} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z"
            tops_svg.append(f'<defs>{defs_grad}</defs><path d="{wedge_d}" fill="url(#{grad_id})" stroke="#ffffff" stroke-width="1.5" class="pie-slice pie-part-{idx}" data-tip="{safe_tip}" />')

        if pct >= 4.5:
            mid_a = t1 + span / 2.0
            lx, ly = cx + rx * 0.64 * math.cos(mid_a), cy + ry * 0.64 * math.sin(mid_a) + 4.0
            labels_svg.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="800" font-family="sans-serif" pointer-events="none" style="paint-order:stroke;stroke:rgba(15,23,42,0.85);stroke-width:3px;stroke-linejoin:round;">{pct:.1f}%</text>')

        legend_items_html.append(f'<div class="leg-item" data-idx="{idx}" data-tip="{safe_tip}"><span class="leg-dot" style="background:{col};"></span><span class="leg-name">{safe_name}</span><span class="leg-val">{safe_rp} <b>({pct:.1f}%)</b></span></div>')

    row_count = (len(slices_data) + 1) // 2
    iframe_h = 290 + row_count * 35

    html_code = f"""
    <!DOCTYPE html><html><head><style>
      body {{ margin: 0; padding: 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #0f172a; overflow: hidden; }}
      .card3d {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px 14px 14px 14px; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05); }}
      .pie-slice {{ cursor: pointer; transition: filter 0.18s ease; }}
      .pie-slice:hover, .active-slice {{ filter: brightness(1.12) drop-shadow(0 2px 6px rgba(15,23,42,0.22)); }}
      .leg-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 12px; margin-top: 6px; }}
      @media (max-width: 520px) {{ .leg-grid {{ grid-template-columns: 1fr; }} }}
      .leg-item {{ display: flex; align-items: center; gap: 7px; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 5px 9px; font-size: 11.5px; cursor: pointer; }}
      .leg-item:hover {{ background: #eff6ff; border-color: #93c5fd; }}
      .leg-dot {{ width: 10px; height: 10px; border-radius: 3px; flex-shrink: 0; }}
      .leg-name {{ color: #0f172a; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex: 1; }}
      .leg-val {{ color: #475569; font-size: 11px; font-weight: 500; white-space: nowrap; }}
      .leg-val b {{ color: #c8102e; }}
      .tip3d {{ position: fixed; display: none; pointer-events: none; z-index: 9999; background: rgba(15, 23, 42, 0.96); color: #ffffff; border: 1px solid #38bdf8; border-radius: 8px; padding: 8px 11px; font-size: 12px; line-height: 1.45; box-shadow: 0 8px 20px rgba(15,23,42,0.28); white-space: nowrap; }}
    </style></head><body>
      <div class="card3d">
        <svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%; max-width:440px; height:auto; display:block; margin:0 auto;">
          <ellipse cx="{cx}" cy="{cy + depth + 9}" rx="{rx * 0.93}" ry="{ry * 0.86}" fill="rgba(15,23,42,0.12)" />
          {"".join(walls_svg)}{"".join(tops_svg)}{"".join(labels_svg)}
        </svg>
        <div class="leg-grid">{"".join(legend_items_html)}</div>
      </div>
      <div id="tip" class="tip3d"></div>
      <script>
        const tip = document.getElementById('tip');
        document.querySelectorAll('[data-tip]').forEach(el => {{
          el.addEventListener('mousemove', e => {{
            tip.innerHTML = el.getAttribute('data-tip'); tip.style.display = 'block';
            const pad = 10, r = tip.getBoundingClientRect();
            let left = e.clientX + 14, top = e.clientY - 12;
            if (left + r.width > window.innerWidth - pad) left = e.clientX - r.width - 14;
            if (top + r.height > window.innerHeight - pad) top = window.innerHeight - r.height - pad;
            tip.style.left = Math.max(pad, left) + 'px'; tip.style.top = Math.max(pad, top) + 'px';
          }});
          el.addEventListener('mouseleave', () => {{ tip.style.display = 'none'; }});
        }});
      </script>
    </body></html>
    """
    components.html(html_code, height=max(465, iframe_h))

def build_wa_recap(tgl_obj, zona_str, pic_nama, pic_nik, df_zone, reasons_dict, box_col):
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

    for code, label in [("INB", "🔴 Inbound "), ("HAN", "🔵 Handling"), ("OUT", "🟡 Outbound"), ("HAM", "🟢 Hama    "), ("SKR", "⚪ SKR     ")]:
        sub = df_tmp[df_tmp["Code_Sel"] == code]
        if len(sub) > 0:
            lines.append(f"{label} : {format_box(sub['Box_Num'].sum())} Box ({format_rupiah(sub['Harga_Num'].sum())})")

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

# =========================================================================
# PENCARIAN OPERASIONAL CERDAS + INTEGRASI ERROR PICKING & ULANG TAHUN
# =========================================================================
STOPWORDS_ID = {
    "apa", "apakah", "siapa", "saja", "aja", "yang", "di", "ke", "dari", "dan", "atau",
    "untuk", "buat", "pada", "dengan", "sama", "itu", "ini", "ada", "berapa", "gimana",
    "bagaimana", "tolong", "dong", "ya", "yah", "kak", "pak", "mas", "bro", "bos", "min",
    "mau", "tanya", "nanya", "cari", "cek", "lihat", "info", "data", "soal", "tentang",
    "kasih", "tau", "tahu", "saya", "aku", "kamu", "nya", "kah", "sih", "kok",
    "kalau", "kalo", "misal", "adalah", "dalam", "per", "se", "isi"
}

def extract_search_features(query_str):
    q_norm = str(query_str).lower().strip()
    q_norm = re.sub(r'(\d),(\d)', r'\1.\2', q_norm)

    time_regexes = []
    for m in re.finditer(r'(?:jam|pukul|masuk)\s*(\d{1,2})(?:[:.](\d{2}))?\b|\b(\d{1,2})[:.](\d{2})\b', q_norm):
        hr = int(m.group(1) if m.group(1) is not None else m.group(3))
        mn = m.group(2) if m.group(2) is not None else (m.group(4) if m.group(4) is not None else "00")
        if 0 <= hr <= 24:
            time_regexes.append(rf'(?<![0-9])0?{hr}[:.]{mn}\b')

    zone_regexes = []
    for m in re.finditer(r'\bzon[ea]\s*[-_]?\s*([a-z]{1,3})\b', q_norm):
        z_code = m.group(1)
        if z_code not in {"ini", "itu", "apa"}:
            zone_regexes.append(rf'\bzon[ea]\s*[-_]?\s*{re.escape(z_code)}\b')

    week_tokens = [f"week {m.group(1)}" for m in re.finditer(r'\b(?:week|minggu)\s*(\d+)\b', q_norm)]

    raw_tokens = re.findall(r'[a-z0-9]+(?:\.[0-9]+)?%?', q_norm)
    tokens = []
    for t in raw_tokens:
        if t in STOPWORDS_ID:
            continue
        if len(t) >= 2 or t.isdigit():
            tokens.append(t)
            m_unit = re.match(r'^(\d+(?:\.\d+)?)(gr|kg|ml|lt|ltr|pcs|box|pac|sct|btl)$', t)
            if m_unit and len(m_unit.group(1)) >= 2:
                tokens.append(m_unit.group(1))

    return {
        "q_norm": q_norm,
        "tokens": list(dict.fromkeys(tokens)),
        "time_regexes": time_regexes,
        "zone_regexes": zone_regexes,
        "week_tokens": week_tokens,
    }

def search_single_operational_tab(df, tab_name, features, tab_description=""):
    if df.empty:
        return 0, ""

    q_norm = features["q_norm"]
    tokens = list(features["tokens"])
    time_regexes = features["time_regexes"]
    zone_regexes = features["zone_regexes"]
    week_tokens = features["week_tokens"]

    df_work = df.copy()
    for c in df_work.columns:
        if any(k in c.lower() for k in ["mid", "nik", "material", "wavepick"]):
            df_work[c] = df_work[c].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()

    asks_sensitive_doc = any(k in q_norm for k in ["ktp", "bpjs"])
    if not asks_sensitive_doc:
        drop_priv = [c for c in df_work.columns if any(p in c.lower() for p in ["ktp", "bpjs"])]
        if drop_priv and len(df_work.columns) > len(drop_priv):
            df_work = df_work.drop(columns=drop_priv)

    if "Tanggal" in df_work.columns and len(df_work) > 3:
        non_empty_tgl = df_work["Tanggal"].dropna().astype(str).str.strip()
        non_empty_tgl = non_empty_tgl[non_empty_tgl != ""]
        if len(non_empty_tgl) == 1:
            df_work["Tanggal"] = non_empty_tgl.iloc[0]

    row_blob = df_work.fillna("").astype(str).apply(lambda r: " ".join(r.values), axis=1).str.lower().str.replace(r'(\d),(\d)', r'\1.\2', regex=True)
    col_blob = " ".join(df_work.columns).lower()
    desc_blob = str(tab_description).lower()
    tab_lower = tab_name.lower()

    mid_col = next((c for c in df_work.columns if c.lower() == "mid" or "mid" in c.lower()), None)
    mg2_col = next((c for c in df_work.columns if "mg2" in c.lower()), None)
    if mid_col and mg2_col and any(p in q_norm for p in ["mg2", "satu mg", "sama dengan"]):
        for t in tokens:
            if t.isdigit() and len(t) >= 4:
                exact_m = df_work[df_work[mid_col] == t]
                if not exact_m.empty:
                    target_mg2 = str(exact_m.iloc[0][mg2_col]).strip()
                    sib_df = df_work[df_work[mg2_col].astype(str).str.strip().str.lower() == target_mg2.lower()]
                    if not sib_df.empty:
                        header = f"\n--- DATA TAB [{tab_name}] — SATU MG2 ({target_mg2}) DENGAN MID {t} (TOTAL {len(sib_df)} VARIAN) ---\n"
                        return 120, header + df_to_clean_table(sib_df.head(35))

    scores = pd.Series(0, index=df_work.index, dtype=int)
    tab_header_bonus = 16 if tab_lower in q_norm else 0
    for wk in week_tokens:
        if wk in col_blob:
            tab_header_bonus += 20

    jadwal_cols = [c for c in df_work.columns if any(k in c.lower() for k in ["jadwal", "masuk", "shift", "jam"])]
    if time_regexes and jadwal_cols:
        for rx in time_regexes:
            t_cond = pd.Series(False, index=df_work.index)
            for jc in jadwal_cols:
                t_cond = t_cond | df_work[jc].fillna("").astype(str).str.contains(rx, regex=True, na=False)
            scores += t_cond.astype(int) * 35

    if zone_regexes:
        for z_rx in zone_regexes:
            scores += row_blob.str.contains(z_rx, regex=True, na=False).astype(int) * 35

    id_cols = [c for c in df_work.columns if any(k in c.lower() for k in ["mid", "nik", "tcode", "mg2", "material", "wavepick"])]
    unmatched_long_tokens = []

    for t in tokens:
        if t in col_blob:
            tab_header_bonus += 7
        elif desc_blob and re.search(rf'\b{re.escape(t)}\b', desc_blob):
            tab_header_bonus += 9

        exact_id_hit = pd.Series(False, index=df_work.index)
        for ic in id_cols:
            exact_id_hit = exact_id_hit | (df_work[ic].fillna("").astype(str).str.strip().str.lower() == t)

        sub_hit = row_blob.str.contains(re.escape(t), regex=True, na=False)
        if exact_id_hit.any():
            scores += exact_id_hit.astype(int) * 65
        if sub_hit.any():
            weight = 18 if (t.isdigit() and len(t) >= 4) else (12 if len(t) >= 4 else 7)
            scores += sub_hit.astype(int) * weight
        elif len(t) >= 5 and not t.isdigit():
            unmatched_long_tokens.append(t)

    if unmatched_long_tokens:
        vocab = set(re.findall(r'[a-z]{4,}', col_blob + " " + desc_blob + " " + " ".join(row_blob.head(600).tolist())))
        for ut in unmatched_long_tokens:
            for cw in difflib.get_close_matches(ut, vocab, n=2, cutoff=0.78):
                if cw in col_blob or cw in desc_blob:
                    tab_header_bonus += 8
                f_hit = row_blob.str.contains(re.escape(cw), regex=True, na=False)
                if f_hit.any():
                    scores += f_hit.astype(int) * 10

    is_ranking_q = any(w in q_norm for w in ["tertinggi", "terbanyak", "terbesar", "paling tinggi", "paling banyak", "top", "juara", "terendah", "terkecil", "paling sedikit"])
    matched_df = df_work[scores > 0].copy()
    ket_note = f" | Fungsi Tab: {tab_description}" if tab_description else ""

    if not matched_df.empty:
        matched_df["_score"] = scores[scores > 0]
        max_s = int(matched_df["_score"].max())
        threshold = max(7, int(max_s * 0.55))
        strong_df = matched_df[matched_df["_score"] >= threshold].sort_values(by="_score", ascending=False)
        out_df = strong_df.drop(columns=["_score"]).head(30)
        header = f"\n--- DATA TAB [{tab_name}]{ket_note} (DITEMUKAN TOTAL {len(strong_df)} BARIS, MENAMPILKAN {len(out_df)}) ---\n"
        return max_s + tab_header_bonus, header + df_to_clean_table(out_df)

    if tab_header_bonus >= 9 or (len(df_work) <= 35 and is_ranking_q):
        out_df = df_work.head(35)
        header = f"\n--- DATA TAB [{tab_name}]{ket_note} (TOTAL {len(df_work)} BARIS) ---\n"
        return max(12, tab_header_bonus), header + df_to_clean_table(out_df)

    return 0, ""

def get_damage_analytics_context(sheet_id, query=""):
    df = load_sheet_df(sheet_id, "Warehouse Damage")
    if df.empty:
        return "\n--- DATA WAREHOUSE DAMAGE: Kosong ---\n"

    df_calc = df.copy()
    box_col = get_box_col_name(df_calc)
    df_calc["Box_Num"] = clean_decimal_series(df_calc[box_col]) if box_col else 0.0
    df_calc["Harga_Num"] = clean_rupiah_series(df_calc["Harga"]) if "Harga" in df_calc.columns else 0

    summary_parts = [
        "\n--- ANALISA DATA WAREHOUSE DAMAGE (SATUAN: TOTAL BOX) ---",
        f"Total Data: {len(df_calc)} baris | Total Damage: {format_box(df_calc['Box_Num'].sum())} Box | Total Nilai: {format_rupiah(df_calc['Harga_Num'].sum())}"
    ]

    if query:
        feat = extract_search_features(query)
        dmg_ignore = {"damage", "rusak", "bad", "stock", "bs", "reason", "warehouse", "laporan", "total", "nilai", "harga", "box", "bulan", "tahun", "brand", "zona", "zone", "termahal", "terbanyak", "tertinggi", "rekap", "tampilkan", "valuenya", "value"}
        specific_tokens = [t for t in feat["tokens"] if t not in dmg_ignore and not (t.isdigit() and len(t) == 4 and t.startswith("202"))]
        if specific_tokens:
            blob = df_calc.fillna("").astype(str).apply(lambda r: " ".join(r.values), axis=1).str.lower()
            cond = pd.Series(True, index=df_calc.index)
            for st_tok in specific_tokens:
                cond = cond & blob.str.contains(re.escape(st_tok), regex=True, na=False)
            sub_dmg = df_calc[cond]
            if not sub_dmg.empty:
                summary_parts.append(
                    f"\n[FILTER SPESIFIK '{' '.join(specific_tokens)}' — {len(sub_dmg)} BARIS | {format_box(sub_dmg['Box_Num'].sum())} Box | {format_rupiah(sub_dmg['Harga_Num'].sum())}]:\n"
                    + df_to_clean_table(sub_dmg[df.columns].head(20))
                )

    if "Bulan" in df_calc.columns:
        monthly_rows = []
        for bln, grp in sorted(df_calc.groupby("Bulan", dropna=False), key=lambda x: month_sort_key(x[0])):
            tot_b, tot_v = grp["Box_Num"].sum(), grp["Harga_Num"].sum()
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
                "Brand_Terbanyak": top_b_txt
            })
        if monthly_rows:
            summary_parts.append("\n[REKAP BULANAN]:\n" + df_to_clean_table(pd.DataFrame(monthly_rows)))

    if "Brand" in df_calc.columns:
        rekap_brand = df_calc.groupby("Brand", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index().sort_values(by="Total_Nilai", ascending=False)
        rekap_brand["Total_Box"] = rekap_brand["Total_Box"].apply(format_box) + " Box"
        rekap_brand["Total_Nilai"] = rekap_brand["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[TOP 15 BRAND DAMAGE]:\n" + df_to_clean_table(rekap_brand.head(15)))

    if "Zona" in df_calc.columns:
        rekap_zona = df_calc.groupby("Zona", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index().sort_values(by="Total_Box", ascending=False)
        rekap_zona["Total_Box"] = rekap_zona["Total_Box"].apply(format_box) + " Box"
        rekap_zona["Total_Nilai"] = rekap_zona["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP PER ZONA]:\n" + df_to_clean_table(rekap_zona))

    return "\n".join(summary_parts)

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
            return "\n--- STATUS KEAMANAN INSENTIF: DITOLAK! Dilarang mengecek NIK orang lain. ---\n"

    user_data = df_insentif[df_insentif[nik_col] == clean_login_nik]
    if user_data.empty:
        return f"\n--- STATUS KEAMANAN INSENTIF: Data tidak ditemukan untuk NIK ({clean_login_nik}) ---\n"

    if key_col:
        valid_keyword = str(user_data.iloc[0][key_col]).strip().lower()
        if not valid_keyword or valid_keyword == "nan":
            return "\n--- STATUS KEAMANAN INSENTIF: Kata kunci belum diatur. ---\n"
        if valid_keyword in query.lower():
            safe_data = user_data.drop(columns=[key_col])
            return f"\n--- STATUS KEAMANAN INSENTIF: TERVERIFIKASI UNTUK NIK {clean_login_nik} ---\n" + df_to_clean_table(safe_data)
        return "\n--- STATUS KEAMANAN INSENTIF: TERKUNCI! Wajib sebutkan Kata Kunci pribadi terlebih dahulu. ---\n"
    return "\n--- STATUS KEAMANAN INSENTIF: Kolom Kata Kunci tidak ditemukan ---\n"

def get_operational_context_universal(sheet_id, query, user_nik, user_nama="", history_user_queries=None, extra_image_keywords=""):
    q_low = query.lower()
    sections = []
    past_queries = history_user_queries or []
    prev_user_query = past_queries[-1] if past_queries else ""
    recent_history_blob = " ".join(past_queries[-3:]).lower()

    # 1. Cek Gerbang Privasi Insentif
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
                if kw and kw != "nan" and kw in q_low:
                    user_has_keyword_in_query = True

    if user_has_keyword_in_query or any(k in q_low for k in ["insentif", "kata kunci", "bonus"]):
        sections.append(get_user_insentif_data(sheet_id, user_nik, query))
        if user_has_keyword_in_query:
            return "\n".join(sections)

    df_identitas_ref = load_identitas_df(sheet_id)

    # 2. Deteksi Ulang Tahun & Kata Ganti Diri Sendiri ("saya") Termasuk Pertanyaan Susulan ("kalau januari?")
    bday_triggers = ["ulang tahun", "ultah", "lahir", "kelahiran", "birthday"]
    bday_query_target = query
    if (not any(k in q_low for k in bday_triggers)) and any(k in recent_history_blob for k in bday_triggers):
        # Jika kalimat susulan menyebut bulan / "bulan depan" / "saya" setelah topik ulang tahun
        if any(re.search(rf'\b{m_w}\b', q_low) for m_w in MONTH_MAP_ID) or any(w in q_low for w in ["bulan", "hari ini", "saya", "aku"]):
            bday_query_target = f"ulang tahun {query}"

    bday_self_ctx = ep.get_identitas_birthday_and_self_context(
        df_identitas_ref, bday_query_target, user_nik, user_nama
    )
    if bday_self_ctx:
        sections.append(bday_self_ctx)

    # 3. Deteksi Analisa Error Picking (Top 10, Tren, Most Improved, Zero Error, Keaktifan Pengawas)
picking_triggers = [
        "error picking", "salah picking", "kurang picking", "lebih picking", "tertukar",
        "picker", "picking", "zero error", "tidak pernah salah", "ga pernah salah",
        "improve", "membaik", "checker", "pengawas", "wavepick", "salah", "error", "kasus"
    ]
    combined_for_trigger = f"{recent_history_blob} {q_low} {extra_image_keywords}".lower()
    if any(k in combined_for_trigger for k in picking_triggers):
        df_ep_raw = load_sheet_df(sheet_id, "ERROR PICKING")
        df_penc_ref = load_sheet_df(sheet_id, "PENCAPAIAN")
        sections.append(ep.get_error_picking_ai_context(df_ep_raw, df_identitas_ref, df_penc_ref, query))

    # 4. Pindai Paralel Seluruh Tab Operasional (Termasuk Tab Baru di DAFTAR_TABEL)
    active_tabs, tab_descriptions, extra_dmg_kw = get_operational_registry(sheet_id)
    combined_search_str = f"{query} {extra_image_keywords}".strip()
    features = extract_search_features(combined_search_str)

    scored_results = []
    for t_name in active_tabs:
        df_t = load_identitas_df(sheet_id) if t_name.lower() == "identitas" else load_sheet_df(sheet_id, t_name)
        if df_t.empty:
            continue
        sc, txt = search_single_operational_tab(df_t, t_name, features, tab_description=tab_descriptions.get(t_name.lower(), ""))
        if sc > 0 and txt:
            scored_results.append((sc, t_name, txt))

    if (not scored_results or max(x[0] for x in scored_results) < 15) and prev_user_query:
        combined_features = extract_search_features(f"{prev_user_query} {combined_search_str}")
        for t_name in active_tabs:
            if any(existing_t == t_name for _, existing_t, _ in scored_results):
                continue
            df_t = load_identitas_df(sheet_id) if t_name.lower() == "identitas" else load_sheet_df(sheet_id, t_name)
            if df_t.empty:
                continue
            sc, txt = search_single_operational_tab(df_t, t_name, combined_features, tab_description=tab_descriptions.get(t_name.lower(), ""))
            if sc > 0 and txt:
                scored_results.append((sc, t_name, txt))

    scored_results.sort(key=lambda x: x[0], reverse=True)
    for _, _, txt in scored_results[:4]:
        sections.append(txt)

    # 5. Analisa Warehouse Damage
    damage_triggers = {"damage", "rusak", "bad stock", "bad-stock", "bs", "reason", "hama", "skr", "handling", "termahal"} | extra_dmg_kw
    if any(k in combined_search_str.lower() for k in damage_triggers) or (not sections and "brand" in combined_search_str.lower()):
        sections.append(get_damage_analytics_context(sheet_id, combined_search_str))

    if not sections:
        schema_info = [f"- Tab {t}: ({', '.join(load_sheet_df(sheet_id, t).columns[:8])})" for t in active_tabs if not load_sheet_df(sheet_id, t).empty]
        sections.append("\n--- TIDAK DITEMUKAN BARIS YANG COCOK ---\nTabel Aktif:\n" + "\n".join(schema_info))

    return "\n".join(sections)

def log_chat_to_sheet(nik, nama, pertanyaan, jawaban_ai):
    if not LOG_WEBHOOK_URL:
        return
    try:
        wib = timezone(timedelta(hours=7))
        payload = {
            "action": "log_chat",
            "waktu": datetime.now(wib).strftime("%Y-%m-%d %H:%M:%S"),
            "nik": str(nik).strip(),
            "nama": str(nama).strip(),
            "pertanyaan": str(pertanyaan).strip(),
            "jawaban_ai": str(jawaban_ai).strip()
        }
        requests.post(LOG_WEBHOOK_URL, data=payload, timeout=5)
    except Exception:
        pass

# =========================================================================
# 6. SIDEBAR SIMPEL & SAKLAR SUARA NGOBROL
# =========================================================================
st.sidebar.header("🔐 DC Marunda AI")
user_nik = st.sidebar.text_input("NIK Karyawan:", value="", placeholder="Masukkan NIK pribadi...")

is_valid_user = False
user_nama = None

if user_nik:
    is_valid_user, user_nama = validate_and_get_user(SHEET_ID, user_nik)
    if is_valid_user:
        is_spv_role = str(user_nik).strip().startswith("9")
        role_txt = "Supervisor / Leader" if is_spv_role else "Staff Operasional"
        st.sidebar.success(f"👤 **{user_nama}**\n`{user_nik}` • {role_txt}")

        tts_enabled = st.sidebar.toggle(
            "🔊 Ngobrol Suara AI",
            value=st.session_state.get("opt_tts_reply", True),
            key="opt_tts_reply",
            help="AI menyahut 'Baik, saya cek sebentar' dan membacakan jawaban"
        )

        if st.sidebar.button("➕ Percakapan Baru", use_container_width=True):
            st.session_state["chat_ops_v60"] = []
            st.session_state["chat_umum_v60"] = []
            st.rerun()

        if st.sidebar.button("🔄 Sinkronisasi Data", use_container_width=True):
            st.cache_data.clear()
            for k in list(st.session_state.keys()):
                if k.startswith("_backup_df_"):
                    del st.session_state[k]
            st.rerun()

        with st.sidebar.expander("📚 Tabel Terhubung"):
            connected_tabs, _, _ = get_operational_registry(SHEET_ID)
            for tb in connected_tabs:
                df_check = load_identitas_df(SHEET_ID) if tb.lower() == "identitas" else load_sheet_df(SHEET_ID, tb)
                st.caption(f"{'✅' if not df_check.empty else '⚠️'} **{tb}** ({len(df_check)})")
            st.caption("✅ **Warehouse Damage**")
            st.caption("🔒 **INSENTIF**")
    else:
        tts_enabled = False
        st.sidebar.error("❌ NIK tidak terdaftar.")
else:
    tts_enabled = False
    st.sidebar.caption("Masukkan NIK resmi Anda untuk memulai.")

# =========================================================================
# 7. STICKY TOP BAR MODERN (4 MENU UTAMA: OPERASIONAL, UMUM, DAMAGE, PICKING)
# =========================================================================
logo_b64 = get_logo_base64("logo.png")
logo_img_tag = f'<img src="data:image/png;base64,{logo_b64}" alt="Logo">' if logo_b64 else "🏢"
MENU_OPTIONS = ["📦 Operasional", "💬 Umum", "⚠️ Damage", "🎯 Picking"]

if "active_menu_v60" not in st.session_state:
    st.session_state["active_menu_v60"] = MENU_OPTIONS[0]

sticky_top = st.container()
with sticky_top:
    st.markdown('<div id="dc-sticky-start"></div>', unsafe_allow_html=True)
    voice_badge = '<span class="dc-voice-pill">🔊 Mode Ngobrol Aktif</span>' if (is_valid_user and tts_enabled) else ""
    st.markdown(
        f'<div class="dc-brand-bar"><div class="dc-brand-left">{logo_img_tag}<span class="dc-brand-name">DC Marunda AI</span></div>{voice_badge}</div>',
        unsafe_allow_html=True
    )
    if is_valid_user:
        if SUPPORTS_SEGMENTED:
            picked_tab = st.segmented_control(
                "Menu",
                options=MENU_OPTIONS,
                default=st.session_state["active_menu_v60"],
                label_visibility="collapsed",
                key="seg_menu_v60"
            )
            if picked_tab in MENU_OPTIONS:
                st.session_state["active_menu_v60"] = picked_tab
            mode_pilihan = st.session_state["active_menu_v60"]
        else:
            mode_pilihan = st.radio("Menu", MENU_OPTIONS, horizontal=True, label_visibility="collapsed")
    else:
        mode_pilihan = None
    st.markdown('<div id="dc-sticky-end"></div>', unsafe_allow_html=True)

# =========================================================================
# 8. KONTEN UTAMA SESUAI MENU
# =========================================================================
if is_valid_user:
    # =====================================================================
    # MODE 4: DASHBOARD ERROR PICKING (DARI MODUL error_picking.py)
    # =====================================================================
    if mode_pilihan == "🎯 Picking":
        c_ep_space, c_ep_ref = st.columns([5, 1])
        with c_ep_ref:
            if st.button("🔄 Refresh", use_container_width=True, key="btn_ref_ep"):
                st.cache_data.clear()
                st.rerun()

        ep.render_error_picking_dashboard(
            load_sheet_df(SHEET_ID, "ERROR PICKING"),
            load_identitas_df(SHEET_ID),
            load_sheet_df(SHEET_ID, "PENCAPAIAN")
        )

    # =====================================================================
    # MODE 3: WAREHOUSE DAMAGE (AUTO RENTANG BULAN TERAKHIR)
    # =====================================================================
    elif mode_pilihan == "⚠️ Damage":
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

                c_yr, c_tgl1, c_tgl2, c_ref = st.columns([0.95, 1.2, 1.2, 0.55])
                with c_yr:
                    pilih_tahun = st.selectbox("🗓️ Tahun:", year_options, index=0, key="analisa_pilih_tahun")

                df_yr_scope = df_all[df_all["Year_Str"] == pilih_tahun].copy() if pilih_tahun != "Semua Tahun" else df_all.copy()
                valid_dates = df_yr_scope["Parsed_Date"].dropna()
                if not valid_dates.empty:
                    max_dt = valid_dates.max()
                    default_start_dt = max_dt.replace(day=1)
                    default_end_dt = max_dt
                else:
                    default_start_dt = wib_now.replace(day=1)
                    default_end_dt = wib_now

                with c_tgl1:
                    tgl_awal = st.date_input("Dari Tanggal:", value=default_start_dt, format="DD/MM/YYYY", key=f"tgl_awal_lm_{pilih_tahun}_{default_start_dt}")
                with c_tgl2:
                    tgl_akhir = st.date_input("Sampai Tanggal:", value=default_end_dt, format="DD/MM/YYYY", key=f"tgl_akhir_lm_{pilih_tahun}_{default_end_dt}")
                with c_ref:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("🔄", help="Muat ulang", use_container_width=True, key="ref_grafik_btn"):
                        st.cache_data.clear()
                        st.rerun()

                df_chart = df_yr_scope.copy()
                if tgl_awal and tgl_akhir and not valid_dates.empty:
                    df_chart = df_chart[(df_chart["Parsed_Date"] >= tgl_awal) & (df_chart["Parsed_Date"] <= tgl_akhir)]

                if df_chart.empty:
                    st.info("Tidak ada data damage pada rentang tanggal tersebut.")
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

                if "Brand" in df_chart.columns:
                    df_b_clean = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    if not df_b_clean.empty:
                        grp_b = df_b_clean.groupby("Brand", as_index=False).agg(Total_Box=("Box_Num", "sum"), Total_Harga=("Harga_Num", "sum"))
                        top_mahal = grp_b.sort_values(by="Total_Harga", ascending=False).iloc[0]
                        top_banyak = grp_b.sort_values(by="Total_Box", ascending=False).iloc[0]
                        h1, h2 = st.columns(2)
                        h1.info(f"💸 **Termahal:** **{top_mahal['Brand']}** ({format_rupiah(top_mahal['Total_Harga'])})")
                        h2.warning(f"📦 **Terbanyak:** **{top_banyak['Brand']}** ({format_box(top_banyak['Total_Box'])} Box)")

                df_export = df_chart.drop(columns=["Parsed_Date", "Year_Str", "Box_Num", "Harga_Num"], errors="ignore")
                st.download_button(
                    label="📥 Download Laporan Periode Ini (.CSV / Excel)",
                    data=df_export.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"Laporan_Warehouse_Damage_{tgl_awal}_{tgl_akhir}.csv",
                    mime="text/csv",
                    use_container_width=True
                )

                st.markdown("---")
                st.markdown("**1. Grafik 3D Damage per Reason (Total Box)**")
                if "Reason" in df_chart.columns:
                    df_chart["Reason_Clean"] = df_chart["Reason"].fillna("").astype(str).str.strip()
                    df_reason_valid = df_chart[~df_chart["Reason_Clean"].str.lower().isin(UNFILLED_TOKENS)].copy()
                    if df_reason_valid.empty:
                        st.info("Belum ada Reason terisi pada rentang tanggal ini.")
                    else:
                        REASON_COLORS = {"inbound": "#dc2626", "handling": "#2563eb", "outbound": "#eab308", "hama": "#16a34a", "skr": "#94a3b8"}
                        grp_r = df_reason_valid.groupby("Reason_Clean", as_index=False).agg(Box=("Box_Num", "sum"), Harga=("Harga_Num", "sum")).sort_values(by="Box", ascending=False)
                        grp_r = grp_r[grp_r["Box"] > 0]
                        tot_r_box = grp_r["Box"].sum()
                        reason_3d_items = [{
                            "label": str(r_row["Reason_Clean"]),
                            "value": float(r_row["Box"]),
                            "header_text": format_header_number(float(r_row["Box"]), compact=False),
                            "color": REASON_COLORS.get(str(r_row["Reason_Clean"]).lower(), "#7c3aed"),
                            "tooltip": f"<b>{html.escape(str(r_row['Reason_Clean']))}</b><br>📦 {format_box(float(r_row['Box']))} Box ({(float(r_row['Box'])/tot_r_box*100 if tot_r_box else 0):.1f}%)<br>💰 {format_rupiah(float(r_row['Harga']))}"
                        } for _, r_row in grp_r.iterrows()]
                        render_3d_bar_chart(reason_3d_items, unit_label="Box", chart_id="reason3d")

                st.markdown("**2. Grafik 3D Pie Damage per Brand (Top 10 & Others)**")
                if "Brand" in df_chart.columns:
                    df_brand = df_chart[df_chart["Brand"].notna() & (df_chart["Brand"].astype(str).str.strip() != "")]
                    grp_brand = df_brand.groupby("Brand", as_index=False).agg(Harga=("Harga_Num", "sum"), Box=("Box_Num", "sum"))
                    grp_brand = grp_brand[grp_brand["Harga"] > 0].sort_values(by="Harga", ascending=False).reset_index(drop=True)
                    if not grp_brand.empty:
                        PIE_PALETTE = ["#dc2626", "#2563eb", "#f59e0b", "#10b981", "#7c3aed", "#0891b2", "#db2777", "#65a30d", "#ea580c", "#4f46e5"]
                        top10_b, rest_b = grp_brand.head(10), grp_brand.iloc[10:]
                        pie_slices = [{
                            "label": f"#{idx_b + 1} {b_row['Brand']}",
                            "value": float(b_row["Harga"]),
                            "rp_text": format_rupiah(float(b_row["Harga"])),
                            "color": PIE_PALETTE[idx_b % len(PIE_PALETTE)],
                            "tooltip": f"<b>#{idx_b + 1} {html.escape(str(b_row['Brand']))}</b><br>💰 {format_rupiah(float(b_row['Harga']))}<br>📦 {format_box(float(b_row['Box']))} Box"
                        } for idx_b, b_row in top10_b.iterrows()]
                        if not rest_b.empty and rest_b["Harga"].sum() > 0:
                            oth_val, oth_box = float(rest_b["Harga"].sum()), float(rest_b["Box"].sum())
                            pie_slices.append({
                                "label": f"Others ({len(rest_b)} Brand)",
                                "value": oth_val,
                                "rp_text": format_rupiah(oth_val),
                                "color": "#64748b",
                                "tooltip": f"<b>Others ({len(rest_b)} Brand)</b><br>💰 {format_rupiah(oth_val)}<br>📦 {format_box(oth_box)} Box"
                            })
                        render_3d_pie_chart(pie_slices)

                c_ztitle, c_zsort = st.columns([3, 1.3])
                with c_ztitle:
                    st.markdown("**3. Grafik 3D Damage per Zona (Total Box)**")
                with c_zsort:
                    sort_zona_desc = st.toggle("Urut Terbesar", value=False, key="sort_zona_3d")

                if "Zona" in df_chart.columns:
                    df_zona = df_chart[df_chart["Zona"].notna() & (df_chart["Zona"].astype(str).str.strip() != "")]
                    grp_zona = df_zona.groupby("Zona", as_index=False).agg(Box=("Box_Num", "sum"), Harga=("Harga_Num", "sum"))
                    grp_zona = grp_zona[grp_zona["Box"] > 0]
                    grp_zona = grp_zona.sort_values(by="Box", ascending=False) if sort_zona_desc else grp_zona.sort_values(by="Zona", ascending=True)
                    if not grp_zona.empty:
                        tot_z_box = grp_zona["Box"].sum()
                        is_compact_z = len(grp_zona) > 10
                        zona_3d_items = [{
                            "label": str(z_row["Zona"]),
                            "value": float(z_row["Box"]),
                            "header_text": format_header_number(float(z_row["Box"]), compact=is_compact_z),
                            "color": "#0284c7",
                            "tooltip": f"<b>{html.escape(str(z_row['Zona']))}</b><br>📦 {format_box(float(z_row['Box']))} Box ({(float(z_row['Box'])/tot_z_box*100 if tot_z_box else 0):.1f}%)<br>💰 {format_rupiah(float(z_row['Harga']))}"
                        } for _, z_row in grp_zona.iterrows()]
                        render_3d_bar_chart(zona_3d_items, unit_label="Box", chart_id="zona3d")

                st.markdown("---")
                if "MID" in df_chart.columns and tot_hrg_all > 0:
                    st.markdown("**🔥 Top 5 Barang (SKU) Nilai Damage Terbesar (Periode Terpilih)**")
                    grp_cols = ["MID", "Desc"] if "Desc" in df_chart.columns else ["MID"]
                    top_sku = df_chart.groupby(grp_cols, as_index=False).agg(Box=("Box_Num", "sum"), Nilai=("Harga_Num", "sum")).sort_values(by="Nilai", ascending=False).head(5)
                    top_sku["Kontribusi (%)"] = top_sku["Nilai"].apply(lambda x: f"{(x / tot_hrg_all * 100):.1f}%")
                    top_sku["Total Box"] = top_sku["Box"].apply(lambda x: f"{format_box(x)} Box")
                    top_sku["Nilai Rupiah"] = top_sku["Nilai"].apply(format_rupiah)
                    st.dataframe(top_sku[grp_cols + ["Total Box", "Nilai Rupiah", "Kontribusi (%)"]], hide_index=True, use_container_width=True)

                if "Bulan" in df_yr_scope.columns and not df_yr_scope.empty:
                    st.markdown(f"**🏆 Rekap Total Value Bulanan & Brand Tertinggi ({pilih_tahun})**")
                    df_yr_calc = df_yr_scope.copy()
                    yr_box_col = get_box_col_name(df_yr_calc)
                    df_yr_calc["Box_Num"] = clean_decimal_series(df_yr_calc[yr_box_col]) if yr_box_col else 0.0
                    df_yr_calc["Harga_Num"] = clean_rupiah_series(df_yr_calc["Harga"]) if "Harga" in df_yr_calc.columns else 0
                    monthly_top = []
                    for bln, grp in sorted(df_yr_calc.groupby("Bulan", dropna=False), key=lambda x: month_sort_key(x[0])):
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
                            "Total Value Bulan (Rp)": format_rupiah(grp["Harga_Num"].sum()),
                            "Total Box Bulan": f"{format_box(grp['Box_Num'].sum())} Box",
                            "Brand Termahal (Rp)": t_hrg_str,
                            "Brand Terbanyak (Box)": t_box_str
                        })
                    if monthly_top:
                        st.dataframe(pd.DataFrame(monthly_top), hide_index=True, use_container_width=True)

            if is_pengawas_9:
                tab_input, tab_grafik = st.tabs(["📱 Input Reason", "📊 Grafik Analisa"])
                with tab_input:
                    df_damage["Baris_Sheet"] = df_damage.index + 2
                    col_f1, col_f2, col_f3 = st.columns([1.2, 1.2, 0.5])
                    with col_f1:
                        pilih_tgl_cal = st.date_input("📅 Tanggal:", value=wib_now, format="DD/MM/YYYY", key="input_tgl")
                    with col_f2:
                        zona_list = df_damage["Zona"].dropna().astype(str).str.strip().unique().tolist() if "Zona" in df_damage.columns else []
                        list_zona = sorted([z for z in zona_list if z != ""])
                        pilih_zona = st.selectbox("📍 Zona:", list_zona) if list_zona else None
                    with col_f3:
                        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                        if st.button("🔄", use_container_width=True, key="ref_in_btn"):
                            st.cache_data.clear()
                            for k in list(st.session_state.keys()):
                                if k.startswith("dmg_") or k.startswith("ver_dmg_") or k.startswith("pg_dmg_"):
                                    del st.session_state[k]
                            st.rerun()

                    df_filtered = df_damage.copy()
                    if pilih_tgl_cal and "Tanggal" in df_filtered.columns:
                        df_filtered = df_filtered[parse_sheet_dates(df_filtered) == pilih_tgl_cal]
                    if pilih_zona and "Zona" in df_filtered.columns:
                        df_filtered = df_filtered[df_filtered["Zona"].astype(str).str.strip() == pilih_zona]

                    if df_filtered.empty:
                        st.info(f"Tidak ada data pada **{pilih_tgl_cal.strftime('%d/%m/%Y')}** di zona tersebut.")
                    else:
                        if "Desc" in df_filtered.columns:
                            df_filtered = df_filtered.sort_values(by="Desc", ascending=True)
                        all_zone_rows = [int(x) for x in df_filtered["Baris_Sheet"].tolist()]
                        box_c = get_box_col_name(df_filtered)
                        filter_key = f"dmg_{pilih_tgl_cal}_{pilih_zona}"
                        ver_key, page_key = f"ver_{filter_key}", f"pg_{filter_key}"

                        REASON_MAP = {"INB": "Inbound", "HAN": "Handling", "OUT": "Outbound", "HAM": "Hama", "SKR": "SKR"}
                        REVERSE_MAP = {v.lower(): k for k, v in REASON_MAP.items()}
                        PILL_OPTIONS = ["🔴 INB", "🔵 HAN", "🟡 OUT", "🟢 HAM", "⚪ SKR"]
                        LABEL_TO_CODE = {"🔴 INB": "INB", "🔵 HAN": "HAN", "🟡 OUT": "OUT", "🟢 HAM": "HAM", "⚪ SKR": "SKR"}
                        CODE_TO_LABEL = {v: k for k, v in LABEL_TO_CODE.items()}
                        CODE_BADGE = {"INB": "🔴 Inbound", "HAN": "🔵 Handling", "OUT": "🟡 Outbound", "HAM": "🟢 Hama", "SKR": "⚪ SKR", "": "⏳ Belum"}

                        if filter_key not in st.session_state:
                            st.session_state[filter_key] = {int(r["Baris_Sheet"]): REVERSE_MAP.get(str(r.get("Reason", "")).strip().lower(), "") for _, r in df_filtered.iterrows()}
                        if ver_key not in st.session_state:
                            st.session_state[ver_key] = 0
                        if page_key not in st.session_state:
                            st.session_state[page_key] = 1

                        current_reasons = st.session_state[filter_key]
                        terisi_count = sum(1 for b in all_zone_rows if current_reasons.get(b, "") != "")
                        prog_ratio = terisi_count / len(all_zone_rows) if all_zone_rows else 0.0
                        st.progress(prog_ratio, text=f"{terisi_count} / {len(all_zone_rows)} Terisi ({int(prog_ratio * 100)}%)")

                        sw1, sw2 = st.columns(2)
                        with sw1:
                            only_unfilled = st.toggle("🔍 Belum Diisi", value=False, key=f"uf_{filter_key}")
                        with sw2:
                            use_table_mode = st.toggle("📋 Tabel PC", value=False, key=f"tm_{filter_key}")

                        df_view = df_filtered[df_filtered["Reason"].fillna("").astype(str).str.strip() == ""].copy() if only_unfilled else df_filtered.copy()
                        if df_view.empty:
                            st.success("🎉 Semua item sudah terisi.")
                        else:
                            ITEMS_PER_PAGE = 10
                            total_items_view = len(df_view)
                            total_pages = max(1, (total_items_view + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
                            if total_pages > 1:
                                page_labels = [f"Hal {p} ({(p-1)*ITEMS_PER_PAGE + 1}-{min(p*ITEMS_PER_PAGE, total_items_view)})" for p in range(1, total_pages + 1)]
                                cur_pg_idx = min(max(0, st.session_state[page_key] - 1), total_pages - 1)
                                picked_pg = st.pills("Hal", options=page_labels, default=page_labels[cur_pg_idx], key=f"pg_pill_{filter_key}_{total_pages}", label_visibility="collapsed") if hasattr(st, "pills") else st.radio("Hal", options=page_labels, index=cur_pg_idx, horizontal=True, label_visibility="collapsed")
                                if picked_pg in page_labels:
                                    st.session_state[page_key] = page_labels.index(picked_pg) + 1
                            else:
                                st.session_state[page_key] = 1

                            active_page = min(max(1, st.session_state[page_key]), total_pages)
                            start_idx = (active_page - 1) * ITEMS_PER_PAGE
                            end_idx = min(start_idx + ITEMS_PER_PAGE, total_items_view)
                            df_page = df_view.iloc[start_idx:end_idx].copy()
                            page_row_mapping = [int(x) for x in df_page["Baris_Sheet"].tolist()]

                            with st.expander(f"⚡ Isi Cepat ({start_idx + 1}–{end_idx})"):
                                quick_target = st.radio("Target", ["Halaman Ini", "Semua di Zona Ini"], horizontal=True, key=f"qt_{filter_key}", label_visibility="collapsed")
                                target_rows = page_row_mapping if "Halaman Ini" in quick_target else [int(x) for x in df_view["Baris_Sheet"].tolist()]
                                q_choice = st.radio("Sumber", PILL_OPTIONS, horizontal=True, key=f"qc_{filter_key}", label_visibility="collapsed")
                                c_q1, c_q2, c_q3 = st.columns(3)
                                if c_q1.button("✅ Isi Kosong", use_container_width=True):
                                    for b_num in target_rows:
                                        if st.session_state[filter_key].get(b_num, "") == "":
                                            st.session_state[filter_key][b_num] = LABEL_TO_CODE[q_choice]
                                    st.session_state[ver_key] += 1
                                    st.rerun()
                                if c_q2.button("🔄 Timpa Semua", use_container_width=True):
                                    for b_num in target_rows:
                                        st.session_state[filter_key][b_num] = LABEL_TO_CODE[q_choice]
                                    st.session_state[ver_key] += 1
                                    st.rerun()
                                if c_q3.button("⏬ Tarik Bawah", use_container_width=True):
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
                                    with st.container(border=True):
                                        st.markdown(f"**#{offset} • `{str(r.get('MID', '-')).strip()}`** — {str(r.get('Desc', '-')).strip()}")
                                        st.caption(f"📦 {r.get('Qty', '-')} {r.get('Uom', '')} (**{box_val} Box**) • 💰 {r.get('Harga', '-')} • **{CODE_BADGE.get(cur_code, '⏳ Belum')}**")
                                        w_key = f"card_{filter_key}_{b_num}_{st.session_state[ver_key]}"
                                        st.pills("Sumber", options=PILL_OPTIONS, default=default_lbl, key=w_key, on_change=on_card_pill_change, args=(filter_key, b_num, w_key, LABEL_TO_CODE), label_visibility="collapsed")
                            else:
                                rows_display = [{
                                    "MID": str(r.get("MID", "")),
                                    "Qty": str(r.get("Qty", "")),
                                    "Box": format_box(clean_decimal_series(pd.Series([r[box_c]])).iloc[0]) if box_c and box_c in r else "-",
                                    "Harga": str(r.get("Harga", "")),
                                    "🔴INB": (st.session_state[filter_key].get(int(r["Baris_Sheet"]), "") == "INB"),
                                    "🔵HAN": (st.session_state[filter_key].get(int(r["Baris_Sheet"]), "") == "HAN"),
                                    "🟡OUT": (st.session_state[filter_key].get(int(r["Baris_Sheet"]), "") == "OUT"),
                                    "🟢HAM": (st.session_state[filter_key].get(int(r["Baris_Sheet"]), "") == "HAM"),
                                    "⚪SKR": (st.session_state[filter_key].get(int(r["Baris_Sheet"]), "") == "SKR"),
                                } for _, r in df_page.iterrows()]
                                edited_df = st.data_editor(pd.DataFrame(rows_display), hide_index=True, use_container_width=True, key=f"editor_{filter_key}_{active_page}_{st.session_state[ver_key]}")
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

                        if st.button("💾 Simpan ke Google Sheet", type="primary", use_container_width=True):
                            if not LOG_WEBHOOK_URL:
                                st.error("LOG_WEBHOOK_URL belum disetting di Secrets!")
                            else:
                                updates_list = [{"row_num": int(b), "reason": REASON_MAP.get(st.session_state[filter_key].get(b, ""), "")} for b in all_zone_rows]
                                with st.spinner("DC Marunda AI sedang menyimpan data..."):
                                    try:
                                        resp = requests.post(LOG_WEBHOOK_URL, data={"action": "update_damage", "updates": json.dumps(updates_list)}, timeout=10)
                                        if "SUCCESS" in resp.text:
                                            st.session_state[f"saved_wa_{filter_key}"] = build_wa_recap(pilih_tgl_cal, pilih_zona, user_nama, user_nik, df_filtered, st.session_state[filter_key], box_c)
                                            st.success("✅ Tersimpan!")
                                            st.cache_data.clear()
                                        else:
                                            st.error(f"Gagal: {resp.text}")
                                    except Exception as e:
                                        st.error(f"Koneksi error: {e}")

                        live_wa_text = build_wa_recap(pilih_tgl_cal, pilih_zona, user_nama, user_nik, df_filtered, st.session_state[filter_key], box_c)
                        with st.expander("📲 Rekap WhatsApp", expanded=(f"saved_wa_{filter_key}" in st.session_state)):
                            st.code(live_wa_text, language="text")

                with tab_grafik:
                    render_grafik_damage(df_damage)
            else:
                render_grafik_damage(df_damage)

    # =====================================================================
    # MODE 1 & 2: CHAT NGOBROL SUARA + AVATAR 3D + ANALISA LENGKAP
    # =====================================================================
    else:
        is_ops_mode = (mode_pilihan == "📦 Operasional")
        state_key = "chat_ops_v60" if is_ops_mode else "chat_umum_v60"
        mic_ver_key = f"mic_ver_{state_key}"

        if state_key not in st.session_state:
            st.session_state[state_key] = []
        if mic_ver_key not in st.session_state:
            st.session_state[mic_ver_key] = 0

        chat_feed = st.container()
        empty_hero_spot = st.empty()

        with chat_feed:
            if len(st.session_state[state_key]) == 0:
                first_name = html.escape(str(user_nama).split()[0]) if user_nama else "Rekan"
                sub_hero = "Tanyakan MID, Jadwal, Ulang Tahun, Damage, atau Error Picking" if is_ops_mode else "Mau ngobrol atau cek apa hari ini?"
                empty_hero_spot.markdown(
                    f"""
                    <div class="dc-empty-state">
                        <img class="dc-empty-avatar" src="{AI_AVATAR_URI}" alt="DC Marunda AI 3D">
                        <div class="dc-empty-hello">Halo, {first_name}</div>
                        <div class="dc-empty-sub">{sub_hero}</div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
            else:
                for idx_m, message in enumerate(st.session_state[state_key]):
                    with st.chat_message(message["role"]):
                        if message.get("image_bytes"):
                            if message["role"] == "assistant":
                                st.image(message["image_bytes"], use_container_width=True)
                            else:
                                st.image(message["image_bytes"], width=250)
                        if message.get("content"):
                            st.markdown(message["content"])
                        if message["role"] == "assistant" and message.get("content"):
                            render_mini_voice_player(message["content"], f"{state_key}_{idx_m}")
                        if message.get("is_generated_image") and message.get("image_bytes"):
                            st.download_button(
                                label="📥 Unduh Gambar",
                                data=message["image_bytes"],
                                file_name=f"DC_Marunda_AI_{idx_m}.jpg",
                                mime="image/jpeg",
                                key=f"dl_gen_img_{idx_m}"
                            )
                        if message.get("sources"):
                            with st.expander(f"📎 Referensi ({len(message['sources'])})"):
                                for src in message["sources"]:
                                    s_url, s_title = src.get("url", ""), src.get("title", "Tautan")
                                    st.markdown(f"- [{s_title}]({s_url})" if s_url else f"- {s_title}")

        fallback_voice_query = None
        if (not SUPPORTS_CHAT_ACCEPT_AUDIO) and SUPPORTS_AUDIO_INPUT:
            with st.popover("🎤", help="Tanya dengan suara"):
                rec_aud = st.audio_input("Suara:", key=f"aud_in_{state_key}_{st.session_state[mic_ver_key]}", label_visibility="collapsed")
                if rec_aud is not None:
                    aud_bytes = rec_aud.getvalue()
                    aud_hash = hashlib.md5(aud_bytes).hexdigest()
                    if aud_hash != st.session_state.get("last_processed_audio_hash"):
                        st.session_state["last_processed_audio_hash"] = aud_hash
                        trans_txt, _ = transcribe_voice_input(aud_bytes, ACTIVE_KEYS, getattr(rec_aud, "name", "suara.wav"), getattr(rec_aud, "type", "audio/wav"))
                        st.session_state[mic_ver_key] += 1
                        if trans_txt:
                            fallback_voice_query = trans_txt

        placeholder_txt = "Ketik atau bicara ke DC Marunda AI..."
        chat_kwargs = {}
        if SUPPORTS_CHAT_ACCEPT_FILE:
            chat_kwargs["accept_file"] = True
            chat_kwargs["file_type"] = ["png", "jpg", "jpeg", "webp"]
        if SUPPORTS_CHAT_ACCEPT_AUDIO:
            chat_kwargs["accept_audio"] = True

        raw_chat_val = st.chat_input(placeholder_txt, **chat_kwargs)
        chat_bar_files_bytes, chat_bar_audio_file, typed_query = None, None, None

        if raw_chat_val is not None:
            if isinstance(raw_chat_val, str):
                typed_query = raw_chat_val.strip()
            else:
                typed_query = str(getattr(raw_chat_val, "text", "") or "").strip()
                attached_files = getattr(raw_chat_val, "files", []) or []
                if attached_files:
                    chat_bar_files_bytes = attached_files[0].getvalue()
                chat_bar_audio_file = getattr(raw_chat_val, "audio", None)

        native_voice_query = None
        if chat_bar_audio_file is not None and not typed_query:
            native_voice_query, _ = transcribe_voice_input(
                chat_bar_audio_file.getvalue(),
                ACTIVE_KEYS,
                filename=getattr(chat_bar_audio_file, "name", "suara.wav"),
                mime_type=getattr(chat_bar_audio_file, "type", "audio/wav")
            )

        if chat_bar_files_bytes and not typed_query and not native_voice_query:
            typed_query = "Tolong cek data produk pada foto ini." if is_ops_mode else "Tolong jelaskan isi foto ini."

        is_from_voice = False
        if typed_query:
            user_query = typed_query
        elif native_voice_query:
            user_query = native_voice_query
            is_from_voice = True
        elif fallback_voice_query:
            user_query = fallback_voice_query
            is_from_voice = True
        else:
            user_query = None

        if user_query:
            empty_hero_spot.empty()
            should_speak_now = bool(tts_enabled or is_from_voice)

            history_user_qs = [
                str(m.get("raw_query") or m.get("content", ""))
                for m in st.session_state[state_key]
                if m["role"] == "user"
            ]

            want_image_gen = (not is_ops_mode) and is_image_generation_intent(user_query, has_attached_image=bool(chat_bar_files_bytes))
            compressed_user_img, img_b64_payload = (None, None)
            if chat_bar_files_bytes and (not want_image_gen):
                compressed_user_img, img_b64_payload = prepare_image_for_vision(chat_bar_files_bytes)

            display_user_text = f"🎤 *{user_query}*" if is_from_voice else user_query
            user_msg_entry = {"role": "user", "content": display_user_text, "raw_query": user_query}
            if compressed_user_img:
                user_msg_entry["image_bytes"] = compressed_user_img
            st.session_state[state_key].append(user_msg_entry)

            with chat_feed:
                with st.chat_message("user"):
                    if compressed_user_img:
                        st.image(compressed_user_img, width=250)
                    st.markdown(display_user_text)

                loader_spot = st.empty()
                wait_phrase = "Baik, saya buatkan gambarnya sebentar..." if want_image_gen else "Baik, saya cek sebentar..."
                loader_spot.markdown(
                    f"""
                    <div class="dc-talking-loader">
                        <img src="{AI_AVATAR_URI}" alt="AI">
                        <div>
                            <div style="font-weight:700;font-size:0.9rem;color:#0f172a;">
                                <span class="dc-wave-bars"><span></span><span></span><span></span><span></span></span>
                                {wait_phrase}
                            </div>
                            <div style="font-size:0.76rem;color:#64748b;">DC Marunda AI sedang memproses permintaan Anda</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
                if should_speak_now:
                    speak_immediately_js("Baik, saya cek sebentar")

                if want_image_gen:
                    en_visual_prompt = craft_image_prompt_smart(user_query, ACTIVE_KEYS)
                    gen_bytes, _ = generate_free_ai_image(en_visual_prompt)
                    loader_spot.empty()

                    with st.chat_message("assistant"):
                        if gen_bytes:
                            st.image(gen_bytes, use_container_width=True)
                            cur_idx = len(st.session_state[state_key])
                            st.download_button("📥 Unduh Gambar", data=gen_bytes, file_name=f"DC_Marunda_AI_{cur_idx}.jpg", mime="image/jpeg", key=f"dl_live_{cur_idx}")
                            st.session_state[state_key].append({"role": "assistant", "content": "", "image_bytes": gen_bytes, "is_generated_image": True})
                            if should_speak_now:
                                speak_immediately_js("Berikut gambar yang sudah saya buatkan.")
                            log_chat_to_sheet(user_nik, user_nama, f"[Gambar] {user_query}", "Gambar dibuat")
                        else:
                            msg_err = "Maaf, pembuat gambar sedang padat. Silakan coba sesaat lagi."
                            st.markdown(msg_err)
                            st.session_state[state_key].append({"role": "assistant", "content": msg_err})

                elif (not is_ops_mode) and img_b64_payload:
                    vis_reply, vis_err = analyze_image_multimodal(user_query, img_b64_payload, user_nama, ACTIVE_KEYS)
                    loader_spot.empty()
                    final_vis = vis_reply if vis_reply else f"⚠️ {vis_err}"
                    cur_idx = len(st.session_state[state_key])
                    with st.chat_message("assistant"):
                        st.markdown(final_vis)
                        render_mini_voice_player(final_vis, f"{state_key}_{cur_idx}")
                    st.session_state[state_key].append({"role": "assistant", "content": final_vis})
                    if should_speak_now and vis_reply:
                        speak_immediately_js(build_natural_speech_text(vis_reply))
                    log_chat_to_sheet(user_nik, user_nama, f"[Foto] {user_query}", final_vis)

                else:
                    bot_reply, web_sources = None, []
                    wib_today_str = datetime.now(timezone(timedelta(hours=7))).strftime("%d %B %Y")

                    ops_img_keywords, ops_img_reading = "", ""
                    if is_ops_mode and img_b64_payload:
                        ops_img_keywords, ops_img_reading, _ = extract_operational_clues_from_image(img_b64_payload, user_query, user_nama, ACTIVE_KEYS)

                    if (not is_ops_mode) and GEMINI_API_KEY:
                        bot_reply, web_sources, _ = ask_dc_marunda_general_ai(user_query, st.session_state[state_key], user_nama)

                    if not bot_reply:
                        if is_ops_mode:
                            context_data = get_operational_context_universal(
                                SHEET_ID,
                                user_query,
                                user_nik,
                                user_nama=user_nama,
                                history_user_queries=history_user_qs,
                                extra_image_keywords=ops_img_keywords
                            )
                            img_block = f"\n[BACAAN FOTO]:\n{ops_img_reading}\n" if ops_img_reading else ""
                            system_prompt = (
                                "Kamu adalah DC Marunda AI, asisten operasional resmi DC Marunda. Jangan menyebut dirimu Gemini, Google, Llama, atau Groq.\n"
                                f"Tanggal hari ini: {wib_today_str}. Pengguna yang sedang login: {user_nama} (NIK: {user_nik}).\n\n"
                                "ATURAN RESMI OPERASIONAL & FORMAT RINGKAS:\n"
                                "1. KALIMAT PEMBUKA NGOBROL: Awali jawaban dengan 1-2 kalimat lisan singkat dan natural yang langsung menyebutkan inti jawabannya (agar nyaman saat dibacakan dengan suara).\n"
                                "2. DIREKTORI INTERNAL RESMI: Seluruh informasi jadwal shift, jabatan/zona, kontak kerja, rekap Error Picking, serta tanggal ulang tahun rekan kerja yang tertera pada [DATA DATABASE OPERASIONAL DC MARUNDA] di bawah adalah direktori internal resmi perusahaan yang DIIZINKAN untuk ditampilkan kepada karyawan yang sudah login. Jangan menolak pertanyaan ulang tahun atau profil direktori yang datanya sudah dilampirkan di bawah.\n"
                                "3. KEAMANAN INSENTIF: Pembatasan privasi hanya berlaku untuk nominal INSENTIF (jika status TERKUNCI, minta Kata Kunci pribadi; tolak mengecek insentif NIK orang lain).\n"
                                "4. DILARANG TABEL MELEBAR (>5 KOLOM): Jika menampilkan profil 1-3 orang atau detail 1 barang yang kolomnya banyak, sajikan sebagai daftar poin vertikal yang rapi (contoh: • **Nama**: ... • **Jabatan**: ... • **Jadwal**: ...). Gunakan tabel ringkas (maksimal 4-5 kolom) hanya untuk daftar perbandingan.\n"
                                "5. SUMBER TUNGGAL: Jawab hanya dari [DATA DATABASE OPERASIONAL DC MARUNDA] tanpa mengarang angka. Gunakan kolom 'Total Box' untuk kuantitas Warehouse Damage.\n"
                                f"{img_block}\n"
                                f"[DATA DATABASE OPERASIONAL DC MARUNDA]:\n{context_data}"
                            )
                        else:
                            refs = search_wikipedia_summary(user_query) + search_news_rss_id(user_query)
                            web_sources = refs[:5]
                            ref_txt = "\n".join(f"- {r['title']}: {r['snippet']}" for r in refs[:6])
                            system_prompt = (
                                "Kamu adalah DC Marunda AI. Jangan menyebut dirimu Gemini, Google, Llama, atau Groq.\n"
                                f"Tanggal: {wib_today_str}. Lawan bicara: {user_nama}.\n"
                                "Jawab dengan gaya ngobrol yang natural, ringkas, akurat, dan tidak bertele-tele."
                                + (f"\n\nReferensi:\n{ref_txt}" if ref_txt else "")
                            )

                        messages_payload = [{"role": "system", "content": system_prompt}]
                        for msg in st.session_state[state_key][-4:]:
                            messages_payload.append({"role": msg["role"], "content": str(msg.get("raw_query") or msg.get("content", ""))})

                        APPROVED_MODELS = [
                            "llama-3.3-70b-versatile",
                            "meta-llama/llama-4-scout-17b-16e-instruct",
                            "openai/gpt-oss-120b",
                            "openai/gpt-oss-20b",
                            "qwen/qwen3-32b",
                            "llama-3.1-8b-instant",
                        ]
                        for api_key in ACTIVE_KEYS:
                            try:
                                client = Groq(api_key=api_key)
                                avail_set = {m.id for m in client.models.list().data}
                                target_models = [m for m in APPROVED_MODELS if m in avail_set] or ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
                                for model_name in target_models:
                                    try:
                                        is_reasoning_mdl = any(k in model_name.lower() for k in ["qwen", "gpt-oss", "deepseek"])
                                        completion = client.chat.completions.create(
                                            model=model_name,
                                            messages=messages_payload,
                                            temperature=0.08,
                                            max_tokens=1600 if is_reasoning_mdl else 950
                                        )
                                        cleaned_ans = clean_llm_output(completion.choices[0].message.content)
                                        if cleaned_ans:
                                            bot_reply = cleaned_ans
                                            break
                                    except Exception:
                                        continue
                                if bot_reply:
                                    break
                            except Exception:
                                continue

                        if (not bot_reply) and is_ops_mode and GEMINI_API_KEY:
                            bot_reply = ask_dc_marunda_operational_backup(system_prompt, st.session_state[state_key], user_query)

                    loader_spot.empty()
                    if bot_reply:
                        cur_idx = len(st.session_state[state_key])
                        with st.chat_message("assistant"):
                            st.markdown(bot_reply)
                            render_mini_voice_player(bot_reply, f"{state_key}_{cur_idx}")
                            if web_sources:
                                with st.expander(f"📎 Referensi ({len(web_sources)})"):
                                    for src in web_sources:
                                        s_url, s_title = src.get("url", ""), src.get("title", "Tautan")
                                        st.markdown(f"- [{s_title}]({s_url})" if s_url else f"- {s_title}")

                        st.session_state[state_key].append({"role": "assistant", "content": bot_reply, "sources": web_sources})
                        if should_speak_now:
                            speak_immediately_js(build_natural_speech_text(bot_reply))
                        tag_voice = "[Suara] " if is_from_voice else ""
                        log_chat_to_sheet(user_nik, user_nama, f"[{mode_pilihan}] {tag_voice}{user_query}", bot_reply)
                    else:
                        st.error("DC Marunda AI sedang sibuk, silakan kirim ulang pesan Anda.")

else:
    st.markdown(
        f"""
        <div class="dc-empty-state">
            <img class="dc-empty-avatar" src="{AI_AVATAR_URI}" alt="DC Marunda AI 3D">
            <div class="dc-empty-hello">DC Marunda AI</div>
            <div class="dc-empty-sub">Masukkan NIK Anda di menu sebelah kiri untuk memulai</div>
        </div>
        """,
        unsafe_allow_html=True
    )
    st.chat_input("Masukkan NIK di sidebar terlebih dahulu...", disabled=True)
