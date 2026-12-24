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
from urllib.parse import quote, unquote
from datetime import datetime, timezone, timedelta

try:
    from PIL import Image
    HAS_PIL = True
except Exception:
    HAS_PIL = False

# Deteksi kapabilitas versi Streamlit secara otomatis agar selalu aman
_CHAT_INPUT_PARAMS = inspect.signature(st.chat_input).parameters
SUPPORTS_CHAT_ACCEPT_FILE = "accept_file" in _CHAT_INPUT_PARAMS
SUPPORTS_AUDIO_INPUT = hasattr(st, "audio_input")

# 1. Konfigurasi Halaman & Icon Aplikasi
st.set_page_config(
    page_title="DC Marunda AI",
    page_icon="logo.png",
    layout="centered"
)

# 2. Daftar Tab Operasional Inti & Deskripsi Bawaan
CORE_OPERATIONAL_TABS = [
    "MID",
    "IDENTITAS",
    "KPI",
    "PENCAPAIAN",
    "T-CODE",
]

DEFAULT_TAB_DESCRIPTIONS = {
    "mid": "Master barang, kode MID, deskripsi produk, MG2, PCS INBOX, isi dalam box, Shelf Life, batas 75% Terima MT, ED / expired",
    "identitas": "Biodata karyawan, NIK, nama, job/jabatan, jadwal masuk shift, tempat tanggal lahir, ulang tahun, alamat, no HP, email, BPJS, KTP",
    "kpi": "Indikator performa gudang DC Marunda, target dan realisasi KPI, WHU, OFR",
    "pencapaian": "Produktivitas karyawan mingguan, Week 1 sampai Week 5 average Qty BOX",
    "t-code": "Panduan transaksi SAP Fiori, Tcode, langkah Cycle Count, Reservasi, Picking Marketing, Wavepick, Running SPKB, Adjustment",
}

RESTRICTED_TABS_LOWER = {
    "insentif",
    "data bi insentif",
    "log_chat",
    "warehouse damage",
    "daftar_tabel",
}

# 3. Inject CSS Executive Soft Light, Sticky Top Bar, & Sticky Bottom Action Dock
st.markdown(
    """
    <head>
        <title>DC Marunda AI</title>
        <meta name='apple-mobile-web-app-title' content='DC Marunda AI'>
        <meta name='application-name' content='DC Marunda AI'>
        <link rel='icon' type='image/png' href='logo.png'>
        <link rel='apple-touch-icon' href='logo.png'>
        <link rel='shortcut icon' href='logo.png'>
    </head>
    <style>
        header[data-testid="stHeader"] {
            background-color: rgba(255, 255, 255, 0.95) !important;
            backdrop-filter: blur(6px);
            border-bottom: 1px solid #e2e8f0;
            z-index: 999 !important;
        }
        /* Sticky Top Bar Executive White + Aksen Merah Marunda */
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) {
            position: sticky !important;
            top: 2.85rem !important;
            z-index: 990 !important;
            background: #ffffff !important;
            color: #0f172a !important;
            padding: 0.55rem 0.85rem 0.6rem 0.85rem !important;
            margin-bottom: 0.65rem !important;
            border-radius: 0 0 14px 14px !important;
            border: 1px solid #e2e8f0 !important;
            border-top: 3px solid #c8102e !important;
            box-shadow: 0 8px 20px -8px rgba(15, 23, 42, 0.12) !important;
        }
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) label,
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) p,
        div[data-testid="stVerticalBlock"] > div:has(#dc-sticky-start):has(#dc-sticky-end) span {
            color: #1e293b !important;
            font-weight: 600 !important;
        }
        /* Sticky Bottom Dock (+ & Suara) Nempel Tepat di Atas Chat Input */
        div[data-testid="stVerticalBlock"] > div:has(#dc-bottom-dock-start):has(#dc-bottom-dock-end) {
            position: sticky !important;
            bottom: 4.15rem !important;
            z-index: 985 !important;
            background: rgba(255, 255, 255, 0.94) !important;
            backdrop-filter: blur(8px);
            padding: 0.35rem 0.55rem !important;
            margin-top: 0.5rem !important;
            border-radius: 14px !important;
            border: 1px solid #cbd5e1 !important;
            box-shadow: 0 -4px 16px -4px rgba(15, 23, 42, 0.10) !important;
        }
        /* Sembunyikan elemen penanda anchor */
        div[data-testid="stElementContainer"]:has(#dc-sticky-start),
        div[data-testid="stElementContainer"]:has(#dc-sticky-end),
        div[data-testid="stElementContainer"]:has(#dc-bottom-dock-start),
        div[data-testid="stElementContainer"]:has(#dc-bottom-dock-end),
        div.element-container:has(#dc-sticky-start),
        div.element-container:has(#dc-sticky-end),
        div.element-container:has(#dc-bottom-dock-start),
        div.element-container:has(#dc-bottom-dock-end) {
            height: 0px !important;
            min-height: 0px !important;
            margin: 0px !important;
            padding: 0px !important;
            overflow: hidden !important;
        }
        .dc-top-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 6px;
            flex-wrap: wrap;
        }
        .dc-top-brand {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .dc-top-brand img {
            width: 40px;
            height: 40px;
            border-radius: 8px;
            object-fit: contain;
            background: #ffffff;
            border: 1px solid #e2e8f0;
            padding: 2px;
            flex-shrink: 0;
        }
        .dc-top-brand-title {
            font-size: 1.35rem;
            font-weight: 800;
            margin: 0;
            line-height: 1.15;
            color: #0f172a !important;
            letter-spacing: -0.01em;
        }
        .dc-top-sub {
            font-size: 0.73rem;
            color: #64748b !important;
            font-weight: 500;
            margin-top: 1px;
        }
        .dc-role-badge {
            background: #f8fafc;
            border: 1px solid #cbd5e1;
            color: #0f172a !important;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 999px;
            white-space: nowrap;
        }
        .dc-dock-hint {
            font-size: 0.75rem;
            color: #475569;
            line-height: 1.3;
            padding-top: 6px;
        }
        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 10px 14px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        }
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

# 4. Ambil Secrets dari Streamlit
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
# ENGINE SUARA (SPEECH-TO-TEXT WHISPER + GEMINI AUDIO & BROWSER TTS)
# =========================================================================
def transcribe_voice_input(audio_bytes, active_groq_keys):
    """Mengubah rekaman suara Bahasa Indonesia menjadi teks (Groq Whisper Turbo + Cadangan Gemini Audio)."""
    if not audio_bytes or len(audio_bytes) < 1200:
        return None, "Rekaman suara terlalu pendek."

    vocab_hint = (
        "DC Marunda, MID, MG2, PCS INBOX, Shelf Life, Terima MT, Warehouse Damage, "
        "Inbound, Handling, Outbound, Hama, SKR, T-Code, SAP Fiori, Wavepick, SPKB, "
        "KPI, WHU, OFR, Insentif, Pencapaian, Zone A, Eceran, Mama Lemon, Soklin, Sedaap."
    )
    errors = []

    # LAPIS 1: Groq Whisper Large V3 Turbo (Sangat Cepat & Akurat)
    for api_key in active_groq_keys:
        try:
            client = Groq(api_key=api_key)
            for w_model in ["whisper-large-v3-turbo", "whisper-large-v3"]:
                try:
                    trans = client.audio.transcriptions.create(
                        file=("suara.wav", audio_bytes),
                        model=w_model,
                        language="id",
                        prompt=vocab_hint,
                        temperature=0.0
                    )
                    txt = str(getattr(trans, "text", "")).strip()
                    if txt:
                        return txt, None
                except Exception as w_err:
                    errors.append(f"{w_model}({str(w_err)[:45]})")
                    continue
        except Exception:
            continue

    # LAPIS 2: Google Gemini Multimodal Audio (Jika Groq Limit)
    if GEMINI_API_KEY:
        b64_aud = base64.b64encode(audio_bytes).decode("utf-8")
        aud_prompt = (
            "Transkripsikan rekaman suara Bahasa Indonesia ini menjadi teks kalimat apa adanya secara akurat. "
            f"Konteks istilah yang mungkin disebut: {vocab_hint} "
            "Kembalikan HANYA teks hasil ucapan pengguna tanpa tanda kutip dan tanpa penjelasan tambahan."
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
                                {"inlineData": {"mimeType": "audio/wav", "data": b64_aud}}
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
                else:
                    errors.append(f"{g_mdl}({g_resp.status_code})")
            except Exception as e:
                errors.append(f"GeminiAudio({str(e)[:45]})")

    return None, " | ".join(errors[:2]) if errors else "Layanan transkripsi suara sedang sibuk."

def speak_text_in_browser(text_md):
    """Membacakan jawaban AI menggunakan suara Bahasa Indonesia bawaan browser (100% Gratis)."""
    if not text_md:
        return
    plain = re.sub(r'```.*?```', ' ', str(text_md), flags=re.DOTALL)
    plain = re.sub(r'[#*`|_~>-]+', ' ', plain)
    plain = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', plain)
    plain = re.sub(r'\s+', ' ', plain).strip()[:900]
    if not plain:
        return
    safe_js_str = json.dumps(plain)
    components.html(
        f"""
        <script>
        try {{
            const synth = window.parent.speechSynthesis || window.speechSynthesis;
            if (synth) {{
                synth.cancel();
                const utter = new SpeechSynthesisUtterance({safe_js_str});
                utter.lang = 'id-ID';
                utter.rate = 1.04;
                synth.speak(utter);
            }}
        }} catch (e) {{}}
        </script>
        """,
        height=0
    )

# =========================================================================
# ENGINE GOOGLE GEMINI AUTO-DISCOVERY (ANTI-404 & KAPASITAS PENUH 4096 TOKEN)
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
        t_g = str(m.get("content", "")).strip()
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
# ENGINE PENCARIAN WEB PINTAR, VISION AI, & IMAGE GENERATOR
# =========================================================================
SEARCH_FILLER_WORDS = {
    "saya", "aku", "gue", "gua", "kamu", "anda", "mau", "ingin", "pengen",
    "tanya", "nanya", "bertanya", "soal", "tentang", "mengenai", "seputar",
    "apa", "apakah", "siapa", "siapakah", "yang", "lagi", "sedang", "dong",
    "ya", "yah", "sih", "kok", "nih", "deh", "kak", "mas", "pak", "bos",
    "bro", "min", "tolong", "coba", "kasih", "tau", "tahu", "jelaskan",
    "ceritakan", "cari", "carikan", "info", "informasi", "gimana", "bagaimana",
    "kenapa", "mengapa", "dimana", "kemana", "kapan", "berapa", "itu", "ini",
    "adalah", "aja", "saja", "paling", "banget", "bgt"
}

TYPO_FIX_MAP = {
    "boming": "populer",
    "booming": "populer",
    "terbarunya": "terbaru",
    "lagunya": "lagu",
    "orangnya": "orang",
    "asalnya": "asal",
    "lahirnya": "lahir",
    "aturan": "peraturan",
}

def should_run_web_search(query_str):
    q = str(query_str).strip().lower()
    if len(q) < 4:
        return False
    casual_only = {
        "halo", "hai", "hi", "tes", "test", "ping", "pagi", "siang", "sore", "malam",
        "makasih", "terima kasih", "thanks", "ok", "oke", "siap", "mantap", "keren"
    }
    if q in casual_only:
        return False
    if any(k in q for k in ["vlookup", "xlookup", "sumifs", "countif", "rumus excel", "pivot table"]):
        return False
    return True

def deterministic_query_cleaner(query_str):
    raw_words = re.findall(r'[a-zA-Z0-9]+', str(query_str).lower())
    cleaned = []
    for w in raw_words:
        w_fixed = TYPO_FIX_MAP.get(w, w)
        if w_fixed in SEARCH_FILLER_WORDS:
            continue
        if len(w_fixed) >= 2 or w_fixed.isdigit():
            cleaned.append(w_fixed)
    cleaned = list(dict.fromkeys(cleaned))
    if not cleaned:
        return str(query_str).strip(), str(query_str).strip(), []
    entity_guess = " ".join(cleaned[:2]) if len(cleaned) >= 2 else cleaned[0]
    news_guess = " ".join(cleaned[:4])
    return entity_guess, news_guess, cleaned

def build_smart_search_plan(query_str, active_keys):
    det_entity, det_news, det_tokens = deterministic_query_cleaner(query_str)
    plan = {
        "entity": det_entity,
        "news_query": det_news,
        "web_query": " ".join(det_tokens[:5]) if det_tokens else query_str.strip(),
        "tokens": det_tokens
    }

    planner_prompt = (
        "Kamu adalah perancang kata kunci pencarian internet Indonesia (tahun sekarang: 2026). "
        "Perbaiki typo dari kalimat pengguna dan buang kata basa-basi. "
        "Kembalikan HANYA JSON satu baris:\n"
        '{"entity": "nama tokoh/topik utama saja maks 3 kata", '
        '"news_query": "kata kunci berita 2-4 kata paling relevan", '
        '"web_query": "kata kunci pencarian spesifik 3-5 kata"}'
    )

    fast_models = ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"]
    for api_key in active_keys:
        try:
            client = Groq(api_key=api_key)
            for mdl in fast_models:
                try:
                    comp = client.chat.completions.create(
                        model=mdl,
                        messages=[
                            {"role": "system", "content": planner_prompt},
                            {"role": "user", "content": str(query_str)}
                        ],
                        temperature=0.0,
                        max_tokens=200
                    )
                    raw = clean_llm_output(comp.choices[0].message.content)
                    m_json = re.search(r'\{.*\}', raw, re.DOTALL)
                    if m_json:
                        parsed = json.loads(m_json.group(0))
                        if str(parsed.get("entity", "")).strip():
                            plan["entity"] = str(parsed["entity"]).strip()
                        if str(parsed.get("news_query", "")).strip():
                            plan["news_query"] = str(parsed["news_query"]).strip()
                        if str(parsed.get("web_query", "")).strip():
                            plan["web_query"] = str(parsed["web_query"]).strip()
                        return plan
                except Exception:
                    continue
        except Exception:
            continue
    return plan

def search_wikipedia_full(entity_query, fallback_query, focus_tokens):
    results = []
    headers = {"User-Agent": "DCMarundaAI/5.7 (Smart Assistant; Jakarta)"}
    queries_to_try = list(dict.fromkeys([q for q in [entity_query, fallback_query] if q and len(q.strip()) >= 2]))

    for lang in ["id", "en"]:
        if results:
            break
        api_url = f"https://{lang}.wikipedia.org/w/api.php"
        for q_try in queries_to_try:
            if results:
                break
            try:
                s_resp = requests.get(
                    api_url,
                    params={"action": "query", "list": "search", "srsearch": q_try, "srlimit": 2, "format": "json"},
                    headers=headers,
                    timeout=4.5
                )
                if s_resp.status_code != 200:
                    continue
                hits = s_resp.json().get("query", {}).get("search", [])
                for hit in hits[:2]:
                    title = hit.get("title", "")
                    if not title:
                        continue
                    ex_resp = requests.get(
                        api_url,
                        params={"action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "format": "json"},
                        headers=headers,
                        timeout=5
                    )
                    pages = ex_resp.json().get("query", {}).get("pages", {})
                    for _, pdata in pages.items():
                        full_txt = str(pdata.get("extract", "")).strip()
                        if not full_txt:
                            continue
                        intro_part = full_txt[:1300]
                        extra_lines = []
                        if len(full_txt) > 1300:
                            rest_lines = [ln.strip() for ln in full_txt[1300:].split("\n") if len(ln.strip()) > 15]
                            expand_kw = set(focus_tokens) | {"2024", "2025", "2026", "lagu", "singel", "album", "karya", "diskografi", "undang", "pasal", "terbaru"}
                            for ln in rest_lines:
                                if any(k in ln.lower() for k in expand_kw):
                                    extra_lines.append(ln)
                                if sum(len(x) for x in extra_lines) > 1700:
                                    break
                        combined_snip = intro_part
                        if extra_lines:
                            combined_snip += "\n  Detail Artikel Terkait:\n  " + "\n  ".join(extra_lines)
                        page_url = f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
                        results.append({
                            "source": f"Wikipedia ({lang.upper()})",
                            "title": title,
                            "snippet": combined_snip[:3100],
                            "url": page_url
                        })
            except Exception:
                continue
    return results

def search_google_news_id(queries_list, max_items=6):
    results = []
    seen = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for q_str in queries_list:
        if not q_str or len(results) >= max_items:
            break
        try:
            rss_url = f"https://news.google.com/rss/search?q={quote(q_str)}&hl=id&gl=ID&ceid=ID:id"
            resp = requests.get(rss_url, headers=headers, timeout=4.5)
            if resp.status_code == 200 and resp.text:
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item"):
                    title = (item.findtext("title") or "").strip()
                    if not title or title.lower() in seen:
                        continue
                    seen.add(title.lower())
                    link = (item.findtext("link") or "").strip()
                    pub_date = (item.findtext("pubDate") or "").strip()
                    src_el = item.find("source")
                    publisher = src_el.text.strip() if (src_el is not None and src_el.text) else "Google News ID"
                    desc_raw = item.findtext("description") or ""
                    desc_clean = re.sub(r'<[^>]+>', ' ', html.unescape(desc_raw)).strip()
                    desc_clean = re.sub(r'\s+', ' ', desc_clean)
                    results.append({
                        "source": f"Berita: {publisher}",
                        "title": title,
                        "snippet": f"[ Terbit: {pub_date} ] {desc_clean[:350]}".strip(),
                        "url": link
                    })
                    if len(results) >= max_items:
                        break
        except Exception:
            continue
    return results

def search_bing_news_id(queries_list, max_items=5):
    results = []
    seen = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for q_str in queries_list:
        if not q_str or len(results) >= max_items:
            break
        try:
            b_url = f"https://www.bing.com/news/search?q={quote(q_str)}&setmkt=id-ID&setlang=id&format=rss"
            resp = requests.get(b_url, headers=headers, timeout=4.5)
            if resp.status_code == 200 and resp.text:
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item"):
                    title = (item.findtext("title") or "").strip()
                    if not title or title.lower() in seen:
                        continue
                    seen.add(title.lower())
                    link = (item.findtext("link") or "").strip()
                    pub_date = (item.findtext("pubDate") or "").strip()
                    desc_raw = item.findtext("description") or ""
                    desc_clean = re.sub(r'<[^>]+>', ' ', html.unescape(desc_raw)).strip()
                    desc_clean = re.sub(r'\s+', ' ', desc_clean)
                    results.append({
                        "source": "Bing News ID",
                        "title": title,
                        "snippet": f"[ Terbit: {pub_date} ] {desc_clean[:420]}".strip(),
                        "url": link
                    })
                    if len(results) >= max_items:
                        break
        except Exception:
            continue
    return results

def gather_live_internet_context(query_str, active_keys):
    if not should_run_web_search(query_str):
        return "", []

    plan = build_smart_search_plan(query_str, active_keys)
    ent_q = plan["entity"]
    news_q = plan["news_query"]
    web_q = plan["web_query"]
    tokens = plan["tokens"]

    search_queries = list(dict.fromkeys([q for q in [news_q, web_q, ent_q] if q]))

    collected = []
    collected.extend(search_wikipedia_full(ent_q, news_q, tokens))
    collected.extend(search_bing_news_id(search_queries, max_items=5))
    collected.extend(search_google_news_id(search_queries, max_items=6))

    if not collected:
        return "", []

    text_blocks = [
        f"\n--- FAKTA INTERNET LIVE HARI INI (Kata Kunci: '{news_q}' / '{ent_q}') ---"
    ]
    unique_sources = []
    seen_titles = set()

    for item in collected:
        t_key = item["title"].lower().strip()
        if not t_key or t_key in seen_titles:
            continue
        seen_titles.add(t_key)
        unique_sources.append(item)
        text_blocks.append(
            f"- [{item['source']}] {item['title']}\n  Isi Referensi: {item['snippet']}"
        )

    return "\n".join(text_blocks[:13]), unique_sources[:10]

def ask_gemini_general(user_query, history_msgs, user_nama, active_groq_keys, use_web=True):
    if not GEMINI_API_KEY:
        return None, [], "GEMINI_API_KEY belum diset"

    wib_today = datetime.now(timezone(timedelta(hours=7))).strftime("%d %B %Y")
    gemini_models = get_safe_gemini_models(GEMINI_API_KEY)
    contents = build_gemini_contents(history_msgs, user_query)
    last_err = ""

    base_sys = (
        f"Kamu adalah asisten AI modern berbahasa Indonesia (berbicara dengan {user_nama}). "
        f"Tanggal hari ini: {wib_today}. Jawab pertanyaan secara akurat, tuntas, faktual, natural, dan langsung ke inti tanpa mengulang sapaan pembuka terus-menerus. "
        "Jangan mengarang judul lagu, pasal peraturan, atau biodata palsu."
    )

    if use_web:
        for g_mdl in gemini_models[:3]:
            url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "systemInstruction": {"parts": [{"text": base_sys}]},
                "contents": contents,
                "tools": [{"googleSearch": {}}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096}
            }
            try:
                resp = requests.post(url, json=payload, timeout=26)
                if resp.status_code == 200:
                    data = resp.json()
                    cands = data.get("candidates", [])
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
                                        "source": "Google Search",
                                        "title": web_info.get("title", "Referensi Google"),
                                        "url": web_info.get("uri", "")
                                    })
                            return clean_llm_output(ans_text), g_sources, None
                else:
                    last_err = f"{g_mdl} Search HTTP {resp.status_code}"
            except Exception as e:
                last_err = str(e)

    py_web_txt, py_sources = ("", [])
    if use_web:
        py_web_txt, py_sources = gather_live_internet_context(user_query, active_groq_keys)

    sys_with_web = base_sys
    if py_web_txt:
        sys_with_web += (
            "\n\nGunakan referensi berita dan Wikipedia terbaru di bawah ini sebagai sumber fakta utama:\n"
            + py_web_txt
        )

    for g_mdl in gemini_models[:4]:
        url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": sys_with_web}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096}
        }
        try:
            resp = requests.post(url, json=payload, timeout=25)
            if resp.status_code == 200:
                data = resp.json()
                cands = data.get("candidates", [])
                if cands:
                    parts = cands[0].get("content", {}).get("parts", [])
                    ans_text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    if ans_text:
                        return clean_llm_output(ans_text), py_sources, None
            else:
                last_err = f"{g_mdl} HTTP {resp.status_code}: {resp.text[:120]}"
        except Exception as e:
            last_err = str(e)

    return None, [], last_err

def ask_gemini_operational_backup(system_prompt_ops, history_msgs, user_query):
    if not GEMINI_API_KEY:
        return None
    gemini_models = get_safe_gemini_models(GEMINI_API_KEY)
    contents = build_gemini_contents(history_msgs, user_query)
    for g_mdl in gemini_models[:3]:
        url = f"https://generativelanguage.googleapis.com/v1beta/{g_mdl}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt_ops}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.05, "maxOutputTokens": 4096}
        }
        try:
            resp = requests.post(url, json=payload, timeout=25)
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
    """Pembaca Gambar Utama via Google Gemini Auto-Model Vision (4096 Tokens agar tidak terpotong) + Cadangan Groq."""
    user_q = prompt_text.strip() if prompt_text.strip() else "Tolong jelaskan isi foto ini secara detail dan akurat."
    instruction = custom_instruction or (
        f"Kamu adalah asisten Vision AI cerdas berbahasa Indonesia (berbicara dengan {user_nama}). "
        "Amati foto/gambar yang dilampirkan dengan sangat teliti dan selesaikan penjelasanmu hingga tuntas (jangan terpotong). "
        "Jika diminta menghitung jumlah orang atau barang, hitung satu per satu per baris secara akurat dan sebutkan totalnya di awal. "
        "Jika ada teks, tabel, label kardus, kode MID, atau dokumen, baca dengan presisi tanpa mengarang tulisan yang buram.\n\n"
        f"Pertanyaan pengguna: {user_q}"
    )
    errors_log = []

    if GEMINI_API_KEY:
        gemini_models = get_safe_gemini_models(GEMINI_API_KEY)
        for g_mdl in gemini_models[:4]:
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
                    "generationConfig": {"temperature": 0.15, "maxOutputTokens": 4096}
                }
                g_resp = requests.post(g_url, json=g_payload, timeout=28)
                if g_resp.status_code == 200:
                    cands = g_resp.json().get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        ans = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                        if ans:
                            return clean_llm_output(ans), None
                else:
                    errors_log.append(f"{g_mdl}({g_resp.status_code})")
            except Exception as e:
                errors_log.append(f"Gemini({str(e)[:60]})")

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
                        messages=[
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": instruction},
                                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                                ]
                            }
                        ],
                        temperature=0.15,
                        max_tokens=1400
                    )
                    ans = clean_llm_output(comp.choices[0].message.content)
                    if ans:
                        return ans, None
                except Exception as m_err:
                    errors_log.append(f"{mdl}({str(m_err)[:50]})")
                    continue
        except Exception:
            continue

    return None, " | ".join(errors_log[:3]) if errors_log else "Pastikan GEMINI_API_KEY sudah disimpan di menu Secrets Streamlit."

def extract_operational_clues_from_image(img_b64, user_query, user_nama, active_keys):
    """Membaca foto label barang/kardus/screenshot SAP di Mode Operasional untuk dicocokkan ke Google Sheet."""
    clue_prompt = (
        "Amati foto operasional gudang ini dengan teliti. "
        "Ekstrak semua kode angka MID (4-8 digit), nama produk/brand, ukuran gramasi/ml, kode MG2, T-Code SAP, zona, atau teks penting yang terlihat di gambar.\n"
        "Kembalikan dalam format JSON satu baris:\n"
        '{"search_keywords": "kata kunci utama untuk dicari di tabel database maksimal 6 kata", '
        '"visual_reading": "ringkasan lengkap semua teks, angka, dan kondisi barang/tabel yang terlihat nyata pada gambar"}\n'
        f"Konteks pertanyaan pengguna: {user_query}"
    )
    raw_vis, err = analyze_image_multimodal(user_query, img_b64, user_nama, active_keys, custom_instruction=clue_prompt)
    if not raw_vis:
        return "", "", err

    m_json = re.search(r'\{.*\}', raw_vis, re.DOTALL)
    if m_json:
        try:
            parsed = json.loads(m_json.group(0))
            kw = str(parsed.get("search_keywords", "")).strip()
            vr = str(parsed.get("visual_reading", "")).strip()
            return kw, vr, None
        except Exception:
            pass
    return "", raw_vis, None

def is_image_generation_intent(query_str, has_attached_image=False, force_mode=False):
    if force_mode:
        return True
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
    en_prompt = user_request
    id_caption = f"Berikut hasil gambar AI untuk: **{user_request}**"
    sys_msg = (
        "Translate and enhance the user's Indonesian image request into a vivid, detailed English visual prompt for the FLUX image generator (max 50 words). "
        "Output ONLY the English visual prompt without quotes or explanations."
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
                        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 400}
                    },
                    timeout=14
                )
                if g_resp.status_code == 200:
                    cands = g_resp.json().get("candidates", [])
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        ans = clean_llm_output(" ".join(p.get("text", "") for p in parts)).strip('"').strip("'")
                        if ans and len(ans) > 5:
                            return ans, id_caption
            except Exception:
                continue

    translator_models = ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"]
    for api_key in active_keys:
        try:
            client = Groq(api_key=api_key)
            for mdl in translator_models:
                try:
                    comp = client.chat.completions.create(
                        model=mdl,
                        messages=[
                            {"role": "system", "content": sys_msg},
                            {"role": "user", "content": user_request}
                        ],
                        temperature=0.35,
                        max_tokens=140
                    )
                    ans = clean_llm_output(comp.choices[0].message.content).strip('"').strip("'")
                    if ans and len(ans) > 5:
                        return ans, id_caption
                except Exception:
                    continue
        except Exception:
            continue
    return en_prompt, id_caption

def generate_free_ai_image(en_prompt):
    seed = random.randint(1000, 999999)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DCMarundaAI/5.7"}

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
    candidate_urls = [
        f"https://image.pollinations.ai/prompt/{encoded_p}?width=1024&height=1024&seed={seed}&nologo=true&model=flux",
        f"https://image.pollinations.ai/prompt/{encoded_p}?width=768&height=768&seed={seed}&nologo=true&model=turbo",
        f"https://image.pollinations.ai/prompt/{encoded_p}?width=768&height=768&seed={seed}&nologo=true",
    ]
    last_error = "Server generator gambar publik sedang padat."
    for url in candidate_urls:
        try:
            resp = requests.get(url, headers=headers, timeout=42)
            ctype = resp.headers.get("Content-Type", "").lower()
            if resp.status_code == 200 and "image" in ctype and len(resp.content) > 4000:
                return resp.content, None
            last_error = f"HTTP {resp.status_code}"
        except Exception as err:
            last_error = str(err)
            continue

    return None, last_error

# =========================================================================
# ENGINE PEMBACA GOOGLE SHEET PINTAR (AUTO-KOREKSI HURUF BESAR/KECIL TAB)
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
        raise RuntimeError("Invalid HTML response from Google Sheets")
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
    candidates = list(dict.fromkeys([
        raw_name,
        raw_name.upper(),
        raw_name.title(),
        smart_cap,
    ]))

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
# ENGINE VISUALISASI GRAFIK 3D EXECUTIVE LIGHT (PPT & MEETING READY)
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

    wall_back = (
        f'<polygon points="{left_pad + dx},{top_pad - dy} {left_pad + plot_w + dx},{top_pad - dy} '
        f'{left_pad + plot_w + dx},{base_y - dy} {left_pad + dx},{base_y - dy}" '
        f'fill="#f8fafc" stroke="#e2e8f0" stroke-width="1" />'
    )
    wall_left = (
        f'<polygon points="{left_pad},{top_pad} {left_pad + dx},{top_pad - dy} '
        f'{left_pad + dx},{base_y - dy} {left_pad},{base_y}" '
        f'fill="#f1f5f9" stroke="#e2e8f0" stroke-width="1" />'
    )
    floor_3d = (
        f'<polygon points="{left_pad},{base_y} {left_pad + dx},{base_y - dy} '
        f'{left_pad + plot_w + dx},{base_y - dy} {left_pad + plot_w},{base_y}" '
        f'fill="#e2e8f0" stroke="#cbd5e1" stroke-width="1" />'
    )

    for i in range(5):
        ratio = i / 4.0
        g_val = y_max * ratio
        gy = base_y - (plot_h * ratio)
        lbl_y = format_header_number(g_val, compact=True)
        grid_list.append(
            f'<polyline points="{left_pad},{gy:.1f} {left_pad + dx},{gy - dy:.1f} {left_pad + plot_w + dx},{gy - dy:.1f}" '
            f'fill="none" stroke="#cbd5e1" stroke-dasharray="3,3" stroke-width="1" />'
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

        defs_list.append(
            f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{base_col}" />'
            f'<stop offset="100%" stop-color="{bot_col}" />'
            f'</linearGradient>'
        )

        safe_label = html.escape(str(it["label"]), quote=True)
        safe_disp = html.escape(str(it["header_text"]), quote=True)
        safe_tip = html.escape(str(it["tooltip"]), quote=True)

        front_rect = f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="url(#{grad_id})" stroke="rgba(15,23,42,0.12)" stroke-width="0.6" />'
        top_face = (
            f'<polygon points="{x:.1f},{y:.1f} {x + dx:.1f},{y - dy:.1f} '
            f'{x + bar_w + dx:.1f},{y - dy:.1f} {x + bar_w:.1f},{y:.1f}" fill="{top_col}" stroke="rgba(15,23,42,0.12)" stroke-width="0.6" />'
        )
        side_face = (
            f'<polygon points="{x + bar_w:.1f},{y:.1f} {x + bar_w + dx:.1f},{y - dy:.1f} '
            f'{x + bar_w + dx:.1f},{base_y - dy:.1f} {x + bar_w:.1f},{base_y:.1f}" fill="{side_col}" stroke="rgba(15,23,42,0.12)" stroke-width="0.6" />'
        )

        hx = x + (bar_w / 2.0) + (dx * 0.55)
        hy = y - dy - 6.0
        if lbl_angle == 0:
            header_svg = (
                f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="middle" fill="#0f172a" '
                f'font-size="{val_font}" font-weight="800" font-family="sans-serif" '
                f'style="paint-order:stroke;stroke:#ffffff;stroke-width:3.5px;stroke-linejoin:round;">{safe_disp}</text>'
            )
        else:
            header_svg = (
                f'<text x="{hx:.1f}" y="{hy:.1f}" text-anchor="start" fill="#0f172a" '
                f'font-size="{val_font}" font-weight="800" font-family="sans-serif" '
                f'transform="rotate({lbl_angle} {hx:.1f} {hy:.1f})" '
                f'style="paint-order:stroke;stroke:#ffffff;stroke-width:3.5px;stroke-linejoin:round;">{safe_disp}</text>'
            )

        lx = x + bar_w / 2.0
        ly = base_y + 15
        if n <= 6:
            x_lbl_svg = (
                f'<text x="{lx:.1f}" y="{ly + 6:.1f}" text-anchor="middle" fill="#1e293b" '
                f'font-size="11.5" font-weight="700" font-family="sans-serif">{safe_label}</text>'
            )
        else:
            x_lbl_svg = (
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" fill="#334155" '
                f'font-size="10.5" font-weight="600" font-family="sans-serif" transform="rotate(-55 {lx:.1f} {ly:.1f})">{safe_label}</text>'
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
        background: #ffffff;
        border: 1px solid #e2e8f0; border-radius: 14px;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
      }}
      .bar3d-item {{
        cursor: pointer; transition: transform 0.18s ease, filter 0.18s ease;
      }}
      .bar3d-item:hover {{
        transform: translateY(-4px); filter: brightness(1.08);
      }}
      .tip3d {{
        position: fixed; display: none; pointer-events: none; z-index: 9999;
        background: rgba(15, 23, 42, 0.96); color: #ffffff;
        border: 1px solid #38bdf8; border-radius: 8px;
        padding: 8px 11px; font-size: 12px; line-height: 1.45;
        box-shadow: 0 8px 20px rgba(15,23,42,0.28); white-space: nowrap;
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
    components.html(html_code, height=420)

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
            wall_d = (
                f"M {x1:.2f} {y1:.2f} "
                f"A {rx:.2f} {ry:.2f} 0 0 1 {x2:.2f} {y2:.2f} "
                f"L {x2:.2f} {y2 + depth:.2f} "
                f"A {rx:.2f} {ry:.2f} 0 0 0 {x1:.2f} {y1 + depth:.2f} Z"
            )
            walls_svg.append(f'<path d="{wall_d}" fill="{side_col}" class="pie-part-{idx}" data-tip="{safe_tip}" />')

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
                f'stroke="#ffffff" stroke-width="1.4" class="pie-slice pie-part-{idx}" data-tip="{safe_tip}" />'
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
                f'<path d="{wedge_d}" fill="url(#{grad_id})" stroke="#ffffff" stroke-width="1.5" '
                f'class="pie-slice pie-part-{idx}" data-tip="{safe_tip}" />'
            )

        if pct >= 4.5:
            mid_a = t1 + span / 2.0
            lx = cx + rx * 0.64 * math.cos(mid_a)
            ly = cy + ry * 0.64 * math.sin(mid_a) + 4.0
            labels_svg.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" fill="#ffffff" '
                f'font-size="11.5" font-weight="800" font-family="sans-serif" pointer-events="none" '
                f'style="paint-order:stroke;stroke:rgba(15,23,42,0.85);stroke-width:3px;stroke-linejoin:round;">'
                f'{pct:.1f}%</text>'
            )

        legend_items_html.append(
            f'<div class="leg-item" data-idx="{idx}" data-tip="{safe_tip}">'
            f'  <span class="leg-dot" style="background:{col};"></span>'
            f'  <span class="leg-name">{safe_name}</span>'
            f'  <span class="leg-val">{safe_rp} <b>({pct:.1f}%)</b></span>'
            f'</div>'
        )

    row_count = (len(slices_data) + 1) // 2
    iframe_h = 290 + row_count * 35

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      body {{
        margin: 0; padding: 0; background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        color: #0f172a; overflow: hidden;
      }}
      .card3d {{
        background: #ffffff;
        border: 1px solid #e2e8f0; border-radius: 14px;
        padding: 10px 14px 14px 14px;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
      }}
      .pie-slice {{
        cursor: pointer; transition: filter 0.18s ease;
      }}
      .pie-slice:hover, .active-slice {{
        filter: brightness(1.12) drop-shadow(0 2px 6px rgba(15,23,42,0.22));
      }}
      .leg-grid {{
        display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 6px 12px; margin-top: 6px;
      }}
      @media (max-width: 520px) {{
        .leg-grid {{ grid-template-columns: 1fr; }}
      }}
      .leg-item {{
        display: flex; align-items: center; gap: 7px;
        background: #f8fafc; border: 1px solid #e2e8f0;
        border-radius: 8px; padding: 5px 9px; font-size: 11.5px; cursor: pointer;
        transition: background 0.15s ease, border-color 0.15s ease;
      }}
      .leg-item:hover {{
        background: #eff6ff; border-color: #93c5fd;
      }}
      .leg-dot {{
        width: 10px; height: 10px; border-radius: 3px; flex-shrink: 0;
      }}
      .leg-name {{
        color: #0f172a; font-weight: 700; white-space: nowrap;
        overflow: hidden; text-overflow: ellipsis; flex: 1;
      }}
      .leg-val {{
        color: #475569; font-size: 11px; font-weight: 500; white-space: nowrap;
      }}
      .leg-val b {{ color: #c8102e; }}
      .tip3d {{
        position: fixed; display: none; pointer-events: none; z-index: 9999;
        background: rgba(15, 23, 42, 0.96); color: #ffffff;
        border: 1px solid #38bdf8; border-radius: 8px;
        padding: 8px 11px; font-size: 12px; line-height: 1.45;
        box-shadow: 0 8px 20px rgba(15,23,42,0.28); white-space: nowrap;
      }}
    </style>
    </head>
    <body>
      <div class="card3d">
        <svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%; max-width:440px; height:auto; display:block; margin:0 auto;">
          <ellipse cx="{cx}" cy="{cy + depth + 9}" rx="{rx * 0.93}" ry="{ry * 0.86}" fill="rgba(15,23,42,0.12)" />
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
    components.html(html_code, height=max(465, iframe_h))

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

# =========================================================================
# ENGINE PENCARIAN OPERASIONAL MULTI-TABEL + KAMUS DAFTAR_TABEL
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

    week_tokens = []
    for m in re.finditer(r'\b(?:week|minggu)\s*(\d+)\b', q_norm):
        week_tokens.append(f"week {m.group(1)}")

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

    tokens = list(dict.fromkeys(tokens))
    return {
        "q_norm": q_norm,
        "tokens": tokens,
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
        if any(k in c.lower() for k in ["mid", "nik"]):
            df_work[c] = df_work[c].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()

    if "Tanggal" in df_work.columns and len(df_work) > 3:
        non_empty_tgl = df_work["Tanggal"].dropna().astype(str).str.strip()
        non_empty_tgl = non_empty_tgl[non_empty_tgl != ""]
        if len(non_empty_tgl) == 1:
            df_work["Tanggal"] = non_empty_tgl.iloc[0]

    row_blob = (
        df_work.fillna("")
        .astype(str)
        .apply(lambda r: " ".join(r.values), axis=1)
        .str.lower()
        .str.replace(r'(\d),(\d)', r'\1.\2', regex=True)
    )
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
                        header = f"\n--- DATA TAB [{tab_name}] — BARANG SATU MG2 ({target_mg2}) DENGAN MID {t} (TOTAL {len(sib_df)} VARIAN) ---\n"
                        return 120, header + df_to_clean_table(sib_df.head(40))

    scores = pd.Series(0, index=df_work.index, dtype=int)
    tab_header_bonus = 0

    if tab_lower in q_norm:
        tab_header_bonus += 16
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
            z_cond = row_blob.str.contains(z_rx, regex=True, na=False)
            scores += z_cond.astype(int) * 35

    id_cols = [c for c in df_work.columns if any(k in c.lower() for k in ["mid", "nik", "tcode", "mg2"])]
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
            close = difflib.get_close_matches(ut, vocab, n=2, cutoff=0.78)
            for cw in close:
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
        total_strong = len(strong_df)
        out_df = strong_df.drop(columns=["_score"]).head(35)
        best_tab_score = max_s + tab_header_bonus
        header = (
            f"\n--- DATA TAB [{tab_name}]{ket_note} "
            f"(DITEMUKAN TOTAL {total_strong} BARIS RELEVAN, MENAMPILKAN {len(out_df)} BARIS) ---\n"
        )
        return best_tab_score, header + df_to_clean_table(out_df)

    if tab_header_bonus >= 9 or (len(df_work) <= 35 and is_ranking_q):
        if is_ranking_q and len(df_work) > 15:
            best_num_col = None
            for c in df_work.columns:
                c_low = c.lower()
                if any(wk in c_low for wk in week_tokens) or any(t in c_low for t in tokens):
                    num_try = pd.to_numeric(df_work[c].fillna("").astype(str).str.replace(r'[^0-9.-]', '', regex=True), errors='coerce')
                    if num_try.notna().sum() > 3:
                        best_num_col = c
                        break
            if not best_num_col:
                for c in df_work.columns:
                    if any(k in c.lower() for k in ["qty", "box", "total", "nilai", "week", "pencapaian"]):
                        num_try = pd.to_numeric(df_work[c].fillna("").astype(str).str.replace(r'[^0-9.-]', '', regex=True), errors='coerce')
                        if num_try.notna().sum() > 3:
                            best_num_col = c
                            break
            if best_num_col:
                df_work["_num_rank"] = pd.to_numeric(df_work[best_num_col].fillna("").astype(str).str.replace(r'[^0-9.-]', '', regex=True), errors='coerce').fillna(-1)
                asc_flag = any(w in q_norm for w in ["terendah", "terkecil", "paling sedikit"])
                if asc_flag:
                    df_ranked = df_work[df_work["_num_rank"] > 0].sort_values(by="_num_rank", ascending=True)
                else:
                    df_ranked = df_work.sort_values(by="_num_rank", ascending=False)
                out_df = df_ranked.drop(columns=["_num_rank"]).head(20)
                header = f"\n--- DATA TAB [{tab_name}]{ket_note} (DIURUTKAN BERDASARKAN '{best_num_col}', TOTAL {len(df_work)} BARIS) ---\n"
                return tab_header_bonus + 25, header + df_to_clean_table(out_df)

        out_df = df_work.head(40)
        header = f"\n--- DATA TAB [{tab_name}]{ket_note} (TOTAL {len(df_work)} BARIS) ---\n"
        return max(12, tab_header_bonus), header + df_to_clean_table(out_df)

    return 0, ""

def get_damage_analytics_context(sheet_id, query=""):
    df = load_sheet_df(sheet_id, "Warehouse Damage")
    if df.empty:
        return "\n--- DATA WAREHOUSE DAMAGE: Kosong atau tidak ditemukan ---\n"
    
    df_calc = df.copy()
    box_col = get_box_col_name(df_calc)
    df_calc["Box_Num"] = clean_decimal_series(df_calc[box_col]) if box_col else 0.0
    df_calc["Harga_Num"] = clean_rupiah_series(df_calc["Harga"]) if "Harga" in df_calc.columns else 0
    
    summary_parts = ["\n--- ANALISA & REKAPITULASI DATA WAREHOUSE DAMAGE (SATUAN: TOTAL BOX) ---"]
    summary_parts.append(
        f"Total Keseluruhan Data: {len(df_calc)} baris | "
        f"Total Damage: {format_box(df_calc['Box_Num'].sum())} Box | "
        f"Total Nilai Rupiah: {format_rupiah(df_calc['Harga_Num'].sum())}"
    )

    if query:
        feat = extract_search_features(query)
        dmg_ignore = {"damage", "rusak", "bad", "stock", "bs", "reason", "warehouse", "laporan", "total", "nilai", "harga", "box", "bulan", "tahun", "brand", "zona", "zone", "termahal", "terbanyak", "tertinggi", "rekap", "tampilkan"}
        specific_tokens = [t for t in feat["tokens"] if t not in dmg_ignore and not (t.isdigit() and len(t) == 4 and t.startswith("202"))]
        if specific_tokens:
            blob = df_calc.fillna("").astype(str).apply(lambda r: " ".join(r.values), axis=1).str.lower()
            cond = pd.Series(True, index=df_calc.index)
            for st_tok in specific_tokens:
                cond = cond & blob.str.contains(re.escape(st_tok), regex=True, na=False)
            sub_dmg = df_calc[cond]
            if not sub_dmg.empty:
                show_cols = [c for c in df.columns]
                summary_parts.append(
                    f"\n[HASIL FILTER SPESIFIK WAREHOUSE DAMAGE UNTUK '{' '.join(specific_tokens)}' — "
                    f"DITEMUKAN {len(sub_dmg)} BARIS | TOTAL: {format_box(sub_dmg['Box_Num'].sum())} Box | "
                    f"NILAI: {format_rupiah(sub_dmg['Harga_Num'].sum())}]:\n"
                    + df_to_clean_table(sub_dmg[show_cols].head(25))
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
        summary_parts.append("\n[REKAP TOP 15 BRAND DAMAGE (URUT NILAI TERTINGGI)]:\n" + df_to_clean_table(rekap_brand.head(15)))
        
    if "Zona" in df_calc.columns:
        rekap_zona = df_calc.groupby("Zona", dropna=False).agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_zona = rekap_zona.sort_values(by="Total_Box", ascending=False)
        rekap_zona["Total_Box"] = rekap_zona["Total_Box"].apply(format_box) + " Box"
        rekap_zona["Total_Nilai"] = rekap_zona["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP DAMAGE PER ZONA]:\n" + df_to_clean_table(rekap_zona))
        
    if "Reason" in df_calc.columns:
        df_calc["Reason_Clean"] = df_calc["Reason"].fillna("Belum Diisi").replace("", "Belum Diisi")
        rekap_reason = df_calc.groupby("Reason_Clean").agg(Total_Box=("Box_Num", "sum"), Total_Nilai=("Harga_Num", "sum")).reset_index()
        rekap_reason["Total_Box"] = rekap_reason["Total_Box"].apply(format_box) + " Box"
        rekap_reason["Total_Nilai"] = rekap_reason["Total_Nilai"].apply(format_rupiah)
        summary_parts.append("\n[REKAP DAMAGE PER REASON]:\n" + df_to_clean_table(rekap_reason))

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

def get_operational_context_universal(sheet_id, query, user_nik, prev_user_query="", extra_image_keywords=""):
    q_low = query.lower()
    sections = []

    # Keamanan Insentif tetap divalidasi ketat murni dari teks/ucapan pengguna & NIK login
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

    active_tabs, tab_descriptions, extra_dmg_kw = get_operational_registry(sheet_id)
    combined_search_str = f"{query} {extra_image_keywords}".strip()
    features = extract_search_features(combined_search_str)

    scored_results = []
    for t_name in active_tabs:
        df_t = load_sheet_df(sheet_id, t_name)
        if df_t.empty:
            continue
        t_desc = tab_descriptions.get(t_name.lower(), "")
        sc, txt = search_single_operational_tab(df_t, t_name, features, tab_description=t_desc)
        if sc > 0 and txt:
            scored_results.append((sc, t_name, txt))

    if (not scored_results or max(x[0] for x in scored_results) < 15) and prev_user_query:
        combined_features = extract_search_features(f"{prev_user_query} {combined_search_str}")
        for t_name in active_tabs:
            if any(existing_t == t_name for _, existing_t, _ in scored_results):
                continue
            df_t = load_sheet_df(sheet_id, t_name)
            if df_t.empty:
                continue
            t_desc = tab_descriptions.get(t_name.lower(), "")
            sc, txt = search_single_operational_tab(df_t, t_name, combined_features, tab_description=t_desc)
            if sc > 0 and txt:
                scored_results.append((sc, t_name, txt))

    scored_results.sort(key=lambda x: x[0], reverse=True)
    for _, _, txt in scored_results[:4]:
        sections.append(txt)

    damage_triggers = {"damage", "rusak", "bad stock", "bad-stock", "bs", "reason", "hama", "skr", "handling", "termahal"} | extra_dmg_kw
    if any(k in combined_search_str.lower() for k in damage_triggers) or (not sections and "brand" in combined_search_str.lower()):
        sections.append(get_damage_analytics_context(sheet_id, combined_search_str))

    if not sections:
        schema_info = []
        for t_name in active_tabs:
            df_t = load_sheet_df(sheet_id, t_name)
            if not df_t.empty:
                t_desc = tab_descriptions.get(t_name.lower(), "")
                desc_str = f" — {t_desc}" if t_desc else ""
                schema_info.append(f"- Tab {t_name}: kolom ({', '.join(df_t.columns[:10])}){desc_str}")
        sections.append(
            "\n--- HASIL PENCARIAN DATABASE: TIDAK DITEMUKAN BARIS YANG COCOK DENGAN KATA KUNCI TERSEBUT ---\n"
            "Daftar Tabel Operasional yang aktif saat ini:\n" + "\n".join(schema_info)
        )

    return "\n".join(sections)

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
        requests.post(LOG_WEBHOOK_URL, data=payload, timeout=5)
    except Exception:
        pass

# =========================================================================
# 6. SIDEBAR ACCESS CONTROL & DAFTAR TABEL TERHUBUNG
# =========================================================================
st.sidebar.header("🔐 Access Control")
user_nik = st.sidebar.text_input("Masukkan NIK Anda Sendiri:", value="", placeholder="Contoh: 5104001")
st.sidebar.caption("⚠️ *Wajib menggunakan NIK pribadi Anda. Dilarang menggunakan NIK orang lain.*")

is_valid_user = False
user_nama = None

if user_nik:
    is_valid_user, user_nama = validate_and_get_user(SHEET_ID, user_nik)
    if is_valid_user:
        is_spv_role = str(user_nik).strip().startswith("9")
        role_txt = "Supervisor / Leader" if is_spv_role else "Staff Operasional"
        st.sidebar.success(f"👤 **{user_nama}**\nNIK: `{user_nik}`\nAkses: **{role_txt}**")
        if GEMINI_API_KEY:
            st.sidebar.caption("✨ **Google Gemini AI + Voice:** Aktif")
        if st.sidebar.button("🔄 Sinkronisasi Ulang Data Sheet", use_container_width=True):
            st.cache_data.clear()
            for k in list(st.session_state.keys()):
                if k.startswith("_backup_df_"):
                    del st.session_state[k]
            st.rerun()
        with st.sidebar.expander("📚 Tabel Operasional Terhubung"):
            connected_tabs, tab_descs, _ = get_operational_registry(SHEET_ID)
            for tb in connected_tabs:
                df_check = load_sheet_df(SHEET_ID, tb)
                icon_st = "✅" if not df_check.empty else "⚠️"
                st.caption(f"{icon_st} **{tb}** ({len(df_check)} baris)")
            st.caption("✅ **Warehouse Damage** (Analitik 3D)")
            st.caption("🔒 **INSENTIF** (Terkunci Kata Kunci)")
            st.caption("💡 *Tambah sheet baru cukup isi di tab `DAFTAR_TABEL` (Kolom A: Nama Tab, Kolom B: Keterangan).*")
    else:
        st.sidebar.error("❌ NIK Tidak Terdaftar di Data Karyawan!")
else:
    st.sidebar.info("Masukkan NIK resmi Anda di tab **IDENTITAS** untuk membuka akses.")

# =========================================================================
# 7. STICKY TOP BAR EXECUTIVE WHITE (FREEZE SAAT SCROLL)
# =========================================================================
logo_b64 = get_logo_base64("logo.png")
logo_img_tag = f'<img src="data:image/png;base64,{logo_b64}" alt="Logo">' if logo_b64 else "🏢"

if is_valid_user:
    badge_role = "👔 Supervisor / Leader" if str(user_nik).strip().startswith("9") else "👷 Staff Operasional"
    badge_html = f'<div class="dc-role-badge">🟢 {html.escape(str(user_nama))} • {badge_role}</div>'
else:
    badge_html = '<div class="dc-role-badge">🔒 Menunggu Login NIK</div>'

sticky_top = st.container()
with sticky_top:
    st.markdown('<div id="dc-sticky-start"></div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="dc-top-row">
            <div class="dc-top-brand">
                {logo_img_tag}
                <div>
                    <div class="dc-top-brand-title">DC Marunda AI</div>
                    <div class="dc-top-sub">Smart Warehouse Operations & Loss Analytics</div>
                </div>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True
    )
    if is_valid_user:
        mode_pilihan = st.radio(
            "Pilih Menu Layanan:",
            ["📦 Tanya Operasional", "💬 Obrolan di Luar Operasional", "⚠️ Laporan Warehouse Damage"],
            horizontal=True,
            label_visibility="collapsed"
        )
    else:
        mode_pilihan = None
    st.markdown('<div id="dc-sticky-end"></div>', unsafe_allow_html=True)

# =========================================================================
# 8. KONTEN UTAMA SESUAI MENU YANG DIPILIH
# =========================================================================
if is_valid_user:
    # =====================================================================
    # MODE 3: LAPORAN WAREHOUSE DAMAGE (KARTU HP + 3D EXECUTIVE LIGHT)
    # =====================================================================
    if mode_pilihan == "⚠️ Laporan Warehouse Damage":
        col_title, col_ref = st.columns([4, 1])
        with col_title:
            st.subheader("⚠️ Warehouse Damage & Loss Control")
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

                st.markdown("**1. Grafik 3D Damage per Reason (Total Box — Hanya yang Sudah Terisi)**")
                if "Reason" in df_chart.columns:
                    df_chart["Reason_Clean"] = df_chart["Reason"].fillna("").astype(str).str.strip()
                    df_reason_valid = df_chart[~df_chart["Reason_Clean"].str.lower().isin(UNFILLED_TOKENS)].copy()

                    if df_reason_valid.empty:
                        st.info("Belum ada item yang diisi Reason pada periode ini (data 'Belum Diisi' disembunyikan sesuai pengaturan).")
                    else:
                        REASON_COLORS = {
                            "inbound": "#dc2626",
                            "handling": "#2563eb",
                            "outbound": "#eab308",
                            "hama": "#16a34a",
                            "skr": "#94a3b8"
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
                                "color": REASON_COLORS.get(r_name.lower(), "#7c3aed"),
                                "tooltip": f"<b>{html.escape(r_name)}</b><br>📦 Total: {format_box(r_box)} Box ({r_pct:.1f}%)<br>💰 Nilai: {format_rupiah(r_hrg)}"
                            })
                        render_3d_bar_chart(reason_3d_items, unit_label="Box", chart_id="reason3d")
                        if belum_isi_cnt > 0:
                            st.caption(f"ℹ️ *{belum_isi_cnt:,} baris yang belum diisi Reason disembunyikan otomatis agar perbandingan 5 sumber kerusakan terlihat proporsional.*".replace(",", "."))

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
                            "#dc2626", "#2563eb", "#f59e0b", "#10b981", "#7c3aed",
                            "#0891b2", "#db2777", "#65a30d", "#ea580c", "#4f46e5"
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
                                "color": "#0284c7",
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
                                            LOG_WEBHOOK_URL,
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
                st.info("ℹ️ Mode Lihat Grafik 3D Eksekutif (Input Reason khusus NIK Pengawas/Leader berawalan angka 9).")
                render_grafik_damage(df_damage)

    # =====================================================================
    # MODE 1 & 2: CHATBOT V5.7 (CTRL+V FOTO + TOMBOL '+' BAWAH + SUARA MIC)
    # =====================================================================
    else:
        is_ops_mode = (mode_pilihan == "📦 Tanya Operasional")
        state_key = "messages_ops" if is_ops_mode else "messages_umum"
        upl_ver_key = f"upl_ver_{state_key}"
        mic_ver_key = f"mic_ver_{state_key}"

        if upl_ver_key not in st.session_state:
            st.session_state[upl_ver_key] = 0
        if mic_ver_key not in st.session_state:
            st.session_state[mic_ver_key] = 0

        if state_key not in st.session_state:
            if is_ops_mode:
                welcome_msg = (
                    "👋 **Mode Tanya Operasional DC Marunda**\n\n"
                    "- ⌨️ **Ketik / Suara (`🎤`)**: Tanyakan MID, Jadwal, KPI, Pencapaian, T-Code SAP, Analisa Damage, atau **Kata Kunci Insentif**.\n"
                    "- 📸 **Copas Foto (`Ctrl+V`) / Tombol `➕`**: Tempel foto label kardus, barcode MID, atau tabel operasional langsung di kolom bawah untuk dicarikan datanya di Google Sheet!"
                )
            else:
                welcome_msg = (
                    "💬 **Mode Asisten AI Umum Multimodal (Google Gemini + Live Search + Suara)**\n\n"
                    "- 📸 **Copas Foto (`Ctrl+V`) / Tombol `➕`**: Tempel screenshot atau unggah foto langsung di kolom chat bawah.\n"
                    "- 🎤 **Tanya Suara**: Klik tombol **`🎤 Suara`** tepat di atas kolom ketik untuk bicara langsung.\n"
                    "- 🎨 **Buat Gambar AI**: Ketik *\"Buatkan gambar ...\"* atau aktifkan saklar di menu **`➕`**."
                )
            st.session_state[state_key] = [{"role": "assistant", "content": welcome_msg}]

        # 1. RENDER SELURUH RIWAYAT CHAT TERLEBIH DAHULU
        for idx_m, message in enumerate(st.session_state[state_key]):
            with st.chat_message(message["role"]):
                if message.get("image_bytes"):
                    if message["role"] == "assistant":
                        st.image(message["image_bytes"], caption=message.get("image_caption", ""), use_container_width=True)
                    else:
                        st.image(message["image_bytes"], caption=message.get("image_caption", ""), width=280)
                if message.get("content"):
                    st.markdown(message["content"])
                if message.get("is_generated_image") and message.get("image_bytes"):
                    st.download_button(
                        label="📥 Download Gambar (.JPG)",
                        data=message["image_bytes"],
                        file_name=f"DC_Marunda_AI_Image_{idx_m}.jpg",
                        mime="image/jpeg",
                        key=f"dl_gen_img_{idx_m}"
                    )
                if message.get("sources"):
                    with st.expander(f"🌐 Sumber Referensi Internet ({len(message['sources'])} sumber)"):
                        for src in message["sources"]:
                            s_url = src.get("url", "")
                            s_title = src.get("title", "Sumber Web")
                            s_lbl = src.get("source", "Web")
                            if s_url:
                                st.markdown(f"- **[{s_lbl}]** [{s_title}]({s_url})")
                            else:
                                st.markdown(f"- **[{s_lbl}]** {s_title}")

        # Mainkan pembaca suara jika saklar Suara Balasan aktif dan ada balasan baru
        if st.session_state.get("pending_tts_text"):
            tts_to_play = st.session_state.pop("pending_tts_text")
            speak_text_in_browser(tts_to_play)

        # 2. STICKY BOTTOM ACTION DOCK ('➕' & '🎤 Suara' NEMPEL DI BAWAH DEKAT CHAT INPUT)
        popover_attached_bytes = None
        quick_clicked_query = None
        voice_transcribed_query = None
        use_live_web = st.session_state.get("opt_live_web", True)
        force_img_gen = st.session_state.get("opt_force_img", False) if not is_ops_mode else False
        tts_enabled = st.session_state.get("opt_tts_reply", False)

        bottom_dock = st.container()
        with bottom_dock:
            st.markdown('<div id="dc-bottom-dock-start"></div>', unsafe_allow_html=True)
            dk1, dk2, dk3, dk4 = st.columns([0.85, 1.15, 3.2, 0.8])

            with dk1:
                plus_menu = st.popover("➕", use_container_width=True, help="Kamera, Upload Foto, & Opsi Pintar")
                with plus_menu:
                    st.markdown("**📎 Lampiran & Kamera**")
                    if SUPPORTS_CHAT_ACCEPT_FILE:
                        st.caption("💡 *Tips: Anda juga bisa langsung tekan **Ctrl + V** (Paste) foto di kolom ketik bawah!*")
                    pop_up_file = st.file_uploader(
                        "Pilih Foto (JPG/PNG/WEBP):",
                        type=["png", "jpg", "jpeg", "webp"],
                        key=f"pop_img_{state_key}_{st.session_state[upl_ver_key]}"
                    )
                    open_cam = st.toggle(
                        "📷 Buka Kamera HP / Laptop",
                        value=False,
                        key=f"pop_cam_tg_{state_key}_{st.session_state[upl_ver_key]}"
                    )
                    pop_cam_file = None
                    if open_cam:
                        pop_cam_file = st.camera_input(
                            "Jepret Foto:",
                            key=f"pop_cam_in_{state_key}_{st.session_state[upl_ver_key]}"
                        )

                    picked_pop_media = pop_cam_file if pop_cam_file is not None else pop_up_file
                    if picked_pop_media is not None:
                        popover_attached_bytes = picked_pop_media.getvalue()
                        st.image(popover_attached_bytes, caption="✅ Foto siap dikirim", width=170)
                        if st.button("❌ Lepas Foto", use_container_width=True, key=f"det_pop_{state_key}"):
                            st.session_state[upl_ver_key] += 1
                            st.rerun()

                    st.markdown("---")
                    st.markdown("**⚙️ Pengaturan Asisten**")
                    tts_enabled = st.toggle("🔊 Bacakan Jawaban AI (Suara)", value=tts_enabled, key="opt_tts_reply")

                    if not is_ops_mode:
                        use_live_web = st.toggle("🌐 Pencarian Internet Live", value=use_live_web, key="opt_live_web")
                        force_img_gen = st.toggle("🎨 Mode Buat Gambar AI", value=force_img_gen, key="opt_force_img")
                    else:
                        st.markdown("**⚡ Pertanyaan Cepat Operasional:**")
                        if st.button("📊 Rekap Damage Bulanan", use_container_width=True):
                            quick_clicked_query = "Tampilkan rekap total value warehouse damage bulanan beserta brand tertinggi"
                        if st.button("🏆 Top 10 Brand BS", use_container_width=True):
                            quick_clicked_query = "Tampilkan 10 brand dengan nilai warehouse damage tertinggi"
                        if st.button("🎯 Ringkasan KPI", use_container_width=True):
                            quick_clicked_query = "Tampilkan ringkasan data KPI DC Marunda"
                        if st.button("💻 Daftar T-Code SAP", use_container_width=True):
                            quick_clicked_query = "Tampilkan daftar transaksi dan T-Code SAP Fiori yang tersedia"

            with dk2:
                mic_menu = st.popover("🎤 Suara", use_container_width=True, help="Tanya langsung pakai suara")
                with mic_menu:
                    st.markdown("**🎤 Tanya Pakai Suara**")
                    if SUPPORTS_AUDIO_INPUT:
                        st.caption("Klik ikon mikrofon, ucapkan pertanyaan Anda, lalu klik **Stop** — otomatis terkirim!")
                        recorded_audio = st.audio_input(
                            "Rekam Suara:",
                            key=f"aud_in_{state_key}_{st.session_state[mic_ver_key]}",
                            label_visibility="collapsed"
                        )
                        if recorded_audio is not None:
                            aud_bytes = recorded_audio.getvalue()
                            aud_hash = hashlib.md5(aud_bytes).hexdigest()
                            if aud_hash != st.session_state.get("last_processed_audio_hash"):
                                st.session_state["last_processed_audio_hash"] = aud_hash
                                with st.spinner("🎧 Mendengarkan & mengubah suara ke teks..."):
                                    trans_txt, trans_err = transcribe_voice_input(aud_bytes, ACTIVE_KEYS)
                                st.session_state[mic_ver_key] += 1
                                if trans_txt:
                                    voice_transcribed_query = trans_txt
                                else:
                                    st.warning(f"Suara kurang jelas ({trans_err}). Silakan coba rekam ulang.")
                    else:
                        st.info("Fitur mikrofon membutuhkan versi Streamlit terbaru.")

            with dk3:
                if popover_attached_bytes:
                    st.markdown('<div class="dc-dock-hint">📸 <b>Foto kamera/upload siap!</b> Ketik pertanyaan di bawah.</div>', unsafe_allow_html=True)
                elif force_img_gen and not is_ops_mode:
                    st.markdown('<div class="dc-dock-hint">🎨 <b>Mode Buat Gambar Aktif</b> — Ketik deskripsi visual di bawah.</div>', unsafe_allow_html=True)
                elif is_ops_mode:
                    hint_paste = "Copas foto (<b>Ctrl+V</b>), " if SUPPORTS_CHAT_ACCEPT_FILE else ""
                    st.markdown(f'<div class="dc-dock-hint">🔒 <b>Data Gudang</b> • {hint_paste}klik <b>➕</b> atau <b>🎤 Suara</b></div>', unsafe_allow_html=True)
                else:
                    hint_paste = "Copas foto (<b>Ctrl+V</b>), " if SUPPORTS_CHAT_ACCEPT_FILE else ""
                    st.markdown(f'<div class="dc-dock-hint">✨ <b>Gemini + Web</b> • {hint_paste}klik <b>➕</b> atau <b>🎤 Suara</b></div>', unsafe_allow_html=True)

            with dk4:
                if st.button("🗑️", key=f"clr_{state_key}", use_container_width=True, help="Bersihkan riwayat chat ini"):
                    del st.session_state[state_key]
                    st.rerun()

            st.markdown('<div id="dc-bottom-dock-end"></div>', unsafe_allow_html=True)

        # 3. KOLOM CHAT INPUT BAWAH (MENDUKUNG LANGSUNG CTRL+V PASTE FOTO & TOMBOL '+' BAWAAN)
        if is_ops_mode:
            placeholder_txt = "Ketik / Ctrl+V foto label MID, tanya jadwal, SAP, atau Kata Kunci insentif..."
        elif force_img_gen:
            placeholder_txt = "Deskripsikan gambar yang ingin dibuat (contoh: Poster K3 forklift di gudang)..."
        else:
            placeholder_txt = "Ketik / Ctrl+V foto langsung di sini, tanya berita terbaru, atau 'Buatkan gambar...'..."

        chat_bar_files_bytes = None
        typed_query = None

        if SUPPORTS_CHAT_ACCEPT_FILE:
            raw_chat_val = st.chat_input(
                f"Halo {user_nama}, {placeholder_txt}",
                accept_file=True,
                file_type=["png", "jpg", "jpeg", "webp"]
            )
            if raw_chat_val is not None:
                if isinstance(raw_chat_val, str):
                    typed_query = raw_chat_val.strip()
                else:
                    typed_query = str(getattr(raw_chat_val, "text", "") or "").strip()
                    attached_files = getattr(raw_chat_val, "files", []) or []
                    if attached_files:
                        chat_bar_files_bytes = attached_files[0].getvalue()
                        if not typed_query:
                            typed_query = (
                                "Tolong baca informasi produk/MID/data operasional pada gambar ini dan carikan datanya di tabel."
                                if is_ops_mode
                                else "Tolong amati dan jelaskan isi gambar ini secara detail."
                            )
        else:
            raw_chat_val = st.chat_input(f"Halo {user_nama}, {placeholder_txt}")
            if raw_chat_val:
                typed_query = raw_chat_val.strip()

        # Gabungkan sumber gambar (prioritas: Ctrl+V / klip di chat_input -> kamera/upload di tombol ➕)
        final_attached_bytes = chat_bar_files_bytes or popover_attached_bytes

        # Gabungkan sumber pertanyaan (ketik / paste -> rekaman suara 🎤 -> tombol cepat ⚡)
        is_from_voice = False
        if typed_query:
            user_query = typed_query
        elif voice_transcribed_query:
            user_query = voice_transcribed_query
            is_from_voice = True
        else:
            user_query = quick_clicked_query

        # Jika user jepret kamera di ➕ lalu tekan suara atau kirim
        if user_query:
            if not ACTIVE_KEYS and not GEMINI_API_KEY:
                st.error("Gagal membaca API Key di Secrets Streamlit!")
            else:
                prev_user_q = ""
                for past_m in reversed(st.session_state[state_key]):
                    if past_m["role"] == "user":
                        prev_user_q = str(past_m.get("raw_query") or past_m.get("content", ""))
                        break

                want_image_gen = (not is_ops_mode) and is_image_generation_intent(
                    user_query, has_attached_image=bool(final_attached_bytes and not force_img_gen), force_mode=force_img_gen
                )

                compressed_user_img = None
                img_b64_payload = None
                if final_attached_bytes and (not want_image_gen):
                    compressed_user_img, img_b64_payload = prepare_image_for_vision(final_attached_bytes)

                display_user_text = f"🎤 *{user_query}*" if is_from_voice else user_query
                user_msg_entry = {
                    "role": "user",
                    "content": display_user_text,
                    "raw_query": user_query
                }
                if compressed_user_img:
                    user_msg_entry["image_bytes"] = compressed_user_img
                    user_msg_entry["image_caption"] = "Foto Lampiran"

                st.session_state[state_key].append(user_msg_entry)

                # =============================================================
                # CABANG A: PEMBUATAN GAMBAR AI (MODE DI LUAR OPERASIONAL)
                # =============================================================
                if want_image_gen:
                    with st.spinner("🎨 Meracik visual & membuat gambar AI (biasanya 5–15 detik)..."):
                        en_visual_prompt, id_cap = craft_image_prompt_smart(user_query, ACTIVE_KEYS)
                        gen_bytes, gen_err = generate_free_ai_image(en_visual_prompt)

                    if gen_bytes:
                        reply_md = f"{id_cap}\n\n*Prompt Visual:* `{en_visual_prompt}`"
                        st.session_state[state_key].append({
                            "role": "assistant",
                            "content": reply_md,
                            "image_bytes": gen_bytes,
                            "is_generated_image": True
                        })
                        img_indices = [i for i, m in enumerate(st.session_state[state_key]) if m.get("image_bytes")]
                        for old_i in img_indices[:-5]:
                            st.session_state[state_key][old_i].pop("image_bytes", None)
                        log_chat_to_sheet(user_nik, user_nama, f"[Buat Gambar AI] {user_query}", f"Generated: {en_visual_prompt}")
                    else:
                        err_msg = f"⚠️ Server generator gambar gratis sedang padat ({gen_err}). Silakan coba kirim ulang beberapa detik lagi."
                        st.session_state[state_key].append({"role": "assistant", "content": err_msg})

                    if popover_attached_bytes:
                        st.session_state[upl_ver_key] += 1
                    st.rerun()

                # =============================================================
                # CABANG B: TANYA GAMBAR DI LUAR OPERASIONAL (GEMINI VISION 4096)
                # =============================================================
                elif (not is_ops_mode) and img_b64_payload:
                    with st.spinner("👁️ Google Gemini sedang mengamati detail foto..."):
                        vis_reply, vis_err = analyze_image_multimodal(user_query, img_b64_payload, user_nama, ACTIVE_KEYS)

                    if vis_reply:
                        st.session_state[state_key].append({"role": "assistant", "content": vis_reply})
                        if tts_enabled:
                            st.session_state["pending_tts_text"] = vis_reply
                        log_chat_to_sheet(user_nik, user_nama, f"[Vision Umum] {user_query}", vis_reply)
                    else:
                        fail_msg = f"⚠️ Gagal membaca foto ({vis_err})."
                        st.session_state[state_key].append({"role": "assistant", "content": fail_msg})

                    if popover_attached_bytes:
                        st.session_state[upl_ver_key] += 1
                    st.rerun()

                # =============================================================
                # CABANG C: TANYA OPERASIONAL (+ FOTO OPERASIONAL) & CHAT UMUM
                # =============================================================
                else:
                    bot_reply = None
                    web_sources = []
                    last_err = "Gagal memproses pesan."
                    wib_today_str = datetime.now(timezone(timedelta(hours=7))).strftime("%d %B %Y")

                    # Jika di Mode Operasional ada lampiran foto (misal foto kardus/MID/tabel SAP)
                    ops_img_keywords = ""
                    ops_img_reading = ""
                    if is_ops_mode and img_b64_payload:
                        with st.spinner("👁️ Membaca teks/MID pada foto & mencocokkan ke Google Sheet..."):
                            ops_img_keywords, ops_img_reading, _ = extract_operational_clues_from_image(
                                img_b64_payload, user_query, user_nama, ACTIVE_KEYS
                            )

                    if (not is_ops_mode) and GEMINI_API_KEY:
                        with st.spinner("✨ Google Gemini sedang mencari referensi & menyusun jawaban..."):
                            g_ans, g_srcs, g_err = ask_gemini_general(
                                user_query, st.session_state[state_key], user_nama, ACTIVE_KEYS, use_web=use_live_web
                            )
                            if g_ans:
                                bot_reply = g_ans
                                web_sources = g_srcs
                            else:
                                last_err = g_err or last_err

                    if not bot_reply:
                        if is_ops_mode:
                            context_data = get_operational_context_universal(
                                SHEET_ID,
                                user_query,
                                user_nik,
                                prev_user_query=prev_user_q,
                                extra_image_keywords=ops_img_keywords
                            )
                            img_context_block = (
                                f"\n[HASIL PEMBACAAN VISUAL FOTO LAMPIRAN PENGGUNA]:\n{ops_img_reading}\n"
                                if ops_img_reading else ""
                            )
                            system_prompt = (
                                "Kamu adalah DC Marunda AI, asisten data operasional resmi DC Marunda.\n"
                                f"Pengguna login: {user_nama} (NIK: {user_nik}).\n\n"
                                "ATURAN WAJIB MODE OPERASIONAL:\n"
                                "1. SUMBER DATA TUNGGAL: Jawab berdasarkan fakta dan angka di [DATA DATABASE OPERASIONAL DC MARUNDA] (serta hasil bacaan foto lampiran jika pengguna menyertakan gambar). Jangan mengarang data di luar tabel.\n"
                                "2. BACA SEMUA TABEL TERLAMPIR DENGAN TELITI: Perhatikan nama kolom, fungsi tab, dan isi baris di setiap tab yang dilampirkan. Jika ada perbedaan tipis ejaan di kolom sheet (misal 'Shefl Life' atau 'Adjusment'), tetap pahami dan sajikan dengan benar.\n"
                                "3. KEAMANAN INSENTIF: Patuhi status verifikasi insentif. Jika status TERKUNCI, minta pengguna menyebutkan Kata Kunci pribadinya. Tolak tegas permintaan mengecek NIK/kata kunci orang lain.\n"
                                "4. SATUAN WAREHOUSE DAMAGE: Gunakan kolom 'Total Box' untuk kuantitas box kerusakan, bukan kolom Qty eceran.\n"
                                "5. FORMAT JAWABAN BERSIH: Sajikan dengan tabel Markdown rapi atau poin-poin yang jelas dan langsung ke inti tanpa mengulang sapaan pembuka.\n"
                                f"{img_context_block}\n"
                                f"[DATA DATABASE OPERASIONAL DC MARUNDA]:\n{context_data}"
                            )
                        else:
                            web_context_txt = ""
                            if use_live_web:
                                with st.spinner("🌐 Menyaring kata kunci & mencari berita/referensi terbaru..."):
                                    web_context_txt, web_sources = gather_live_internet_context(user_query, ACTIVE_KEYS)

                            if web_context_txt:
                                system_prompt = (
                                    "Kamu adalah asisten AI pengetahuan umum berbahasa Indonesia yang cerdas, faktual, dan objektif.\n"
                                    f"Tanggal hari ini: {wib_today_str}. Nama pengguna: {user_nama}.\n\n"
                                    "ATURAN ANTI-HALUSINASI:\n"
                                    "1. Gunakan fakta pada [FAKTA INTERNET LIVE HARI INI] di bawah untuk menjawab.\n"
                                    "2. Hanya sebutkan judul lagu, tahun rilis, daerah asal, atau isi peraturan yang tertulis nyata di referensi.\n\n"
                                    f"{web_context_txt}"
                                )
                            else:
                                system_prompt = (
                                    "Kamu adalah asisten AI umum berbahasa Indonesia yang jujur, cerdas, dan akurat.\n"
                                    f"Tanggal hari ini: {wib_today_str}. Nama pengguna: {user_nama}."
                                )

                        with st.spinner("Memproses jawaban..."):
                            messages_payload = [{"role": "system", "content": system_prompt}]
                            for msg in st.session_state[state_key][-4:]:
                                messages_payload.append({
                                    "role": msg["role"],
                                    "content": str(msg.get("raw_query") or msg.get("content", ""))
                                })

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
                                    target_models = [m for m in APPROVED_MODELS if m in avail_set]
                                    if not target_models:
                                        target_models = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

                                    for model_name in target_models:
                                        try:
                                            is_reasoning_mdl = any(k in model_name.lower() for k in ["qwen", "gpt-oss", "deepseek"])
                                            completion = client.chat.completions.create(
                                                model=model_name,
                                                messages=messages_payload,
                                                temperature=0.05 if is_ops_mode else 0.1,
                                                max_tokens=1800 if is_reasoning_mdl else 1100
                                            )
                                            raw_ans = completion.choices[0].message.content
                                            cleaned_ans = clean_llm_output(raw_ans)
                                            if cleaned_ans:
                                                bot_reply = cleaned_ans
                                                break
                                        except Exception as m_err:
                                            last_err = str(m_err)
                                            continue
                                    if bot_reply:
                                        break
                                except Exception as err:
                                    last_err = str(err)
                                    continue

                            if (not bot_reply) and is_ops_mode and GEMINI_API_KEY:
                                bot_reply = ask_gemini_operational_backup(system_prompt, st.session_state[state_key], user_query)

                    if popover_attached_bytes:
                        st.session_state[upl_ver_key] += 1

                    if bot_reply:
                        st.session_state[state_key].append({
                            "role": "assistant",
                            "content": bot_reply,
                            "sources": web_sources
                        })
                        if tts_enabled:
                            st.session_state["pending_tts_text"] = bot_reply
                        tag_voice = "[Suara] " if is_from_voice else ""
                        log_chat_to_sheet(user_nik, user_nama, f"[{mode_pilihan}] {tag_voice}{user_query}", bot_reply)
                        st.rerun()
                    else:
                        st.error(f"Gagal memproses pesan: {last_err}")

else:
    st.info("🔒 Silakan masukkan NIK resmi Anda pada menu sidebar di sebelah kiri untuk membuka layanan DC Marunda AI.")
    st.chat_input("🔒 Akses Dikunci: Masukkan NIK resmi Anda di sidebar terlebih dahulu...", disabled=True)
