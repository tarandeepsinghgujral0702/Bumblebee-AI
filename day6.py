import os
import io
import base64
import sqlite3
import urllib.parse
from pathlib import Path
from datetime import datetime
import requests
from bs4 import BeautifulSoup
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader
from PIL import Image
from gtts import gTTS

# Force-load .env from the exact same folder as this script
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

st.set_page_config(
    page_title="Bumblebee AI",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="auto",
)

# --- AUTOBOT SYMBOL (Uses local autobot.png if present, else exact red SVG emblem!) ---
USER_AVATAR_PATH = Path(__file__).resolve().parent / "autobot.png"

AUTOBOT_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
    '<rect width="100" height="100" rx="18" fill="#0d0d11" stroke="#E60000" stroke-width="3"/>'
    '<path d="M26,18 Q50,6 74,18 L50,35 Z" fill="#E60000"/>'
    '<path d="M37,19 Q50,13 63,19 L50,28 Z" fill="#0d0d11"/>'
    '<path d="M8,16 L24,20 L38,37 L18,45 L11,28 Z" fill="#E60000"/>'
    '<path d="M92,16 L76,20 L62,37 L82,45 L89,28 Z" fill="#E60000"/>'
    '<line x1="17" y1="26" x2="31" y2="36" stroke="#0d0d11" stroke-width="2.6"/>'
    '<line x1="14" y1="33" x2="26" y2="41" stroke="#0d0d11" stroke-width="2.6"/>'
    '<line x1="83" y1="26" x2="69" y2="36" stroke="#0d0d11" stroke-width="2.6"/>'
    '<line x1="86" y1="33" x2="74" y2="41" stroke="#0d0d11" stroke-width="2.6"/>'
    '<polygon points="41,38 50,43 59,38 56,50 56,74 44,74 44,50" fill="#E60000"/>'
    '<polygon points="15,49 32,57 32,80 18,71" fill="#E60000"/>'
    '<polygon points="85,49 68,57 68,80 82,71" fill="#E60000"/>'
    '<polygon points="35,55 41,51 41,85 35,82" fill="#E60000"/>'
    '<polygon points="65,55 59,51 59,85 65,82" fill="#E60000"/>'
    '<polygon points="43,78 57,78 60,91 40,91" fill="#E60000"/>'
    '</svg>'
)

if USER_AVATAR_PATH.exists():
    USER_AVATAR = str(USER_AVATAR_PATH)
else:
    USER_AVATAR = "data:image/svg+xml;base64," + base64.b64encode(AUTOBOT_SVG.encode()).decode()

# --- CUSTOM TRANSFORMERS BLACK & YELLOW CSS (Desktop + Mobile Responsive) ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800;900&family=Rajdhani:wght@500;600;700&display=swap');

    .stApp, [data-testid="stAppViewContainer"] {
        background: radial-gradient(circle at top center, #1a1700 0%, #070709 45%, #000000 100%) !important;
        color: #f5f5f5 !important;
        font-family: 'Rajdhani', sans-serif !important;
    }

    header[data-testid="stHeader"] {
        background: rgba(7, 7, 9, 0.85) !important;
        backdrop-filter: blur(8px);
    }

    .block-container {
        padding-top: 4.5rem !important;
        padding-bottom: 6.8rem !important;
        max-width: 920px;
    }

    @keyframes tfShimmer {
        0% { background-position: -200% center; }
        100% { background-position: 200% center; }
    }
    @keyframes tfFlicker {
        0%, 19%, 21%, 23%, 25%, 54%, 56%, 100% {
            text-shadow: 0 0 8px rgba(255, 215, 0, 0.65), 0 0 18px rgba(255, 196, 0, 0.35);
        }
        20%, 24%, 55% {
            text-shadow: none;
        }
    }

    .bee-title {
        font-family: 'Orbitron', sans-serif !important;
        font-size: 2.5rem;
        font-weight: 900;
        text-transform: uppercase;
        letter-spacing: 2px;
        background: linear-gradient(90deg, #FFD700 0%, #FFF3A1 30%, #FFAA00 55%, #FFD700 100%);
        background-size: 200% auto;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        animation: tfShimmer 4s linear infinite;
        margin-bottom: 0.25rem;
    }
    .bee-subtitle {
        font-family: 'Rajdhani', sans-serif !important;
        font-size: 1.12rem;
        font-weight: 600;
        letter-spacing: 0.6px;
        color: #d4c36a;
        margin-bottom: 1.5rem;
    }

    @keyframes headFloat {
        0%, 100% { transform: translateY(0px) rotate(0deg); }
        25% { transform: translateY(-4px) rotate(-3deg); }
        75% { transform: translateY(-2px) rotate(3deg); }
    }
    @keyframes pulseGlow {
        0% { box-shadow: 0 0 8px rgba(255, 215, 0, 0.25); }
        50% { box-shadow: 0 0 22px rgba(255, 215, 0, 0.8); }
        100% { box-shadow: 0 0 8px rgba(255, 215, 0, 0.25); }
    }

    .bee-header {
        display: inline-flex;
        align-items: center;
        gap: 14px;
        margin-bottom: 10px;
        padding: 8px 16px;
        border-radius: 12px;
        background: #0e0e12;
        border: 1px solid rgba(255, 215, 0, 0.45);
    }
    .bee-thinking {
        animation: pulseGlow 1.1s infinite;
        border-color: #FFD700 !important;
        background: #171400;
    }
    .bee-thinking .bee-img {
        animation: headFloat 1.2s ease-in-out infinite;
    }
    .bee-name {
        font-family: 'Orbitron', sans-serif !important;
        font-weight: 800;
        color: #FFD700;
        font-size: 0.92rem;
        letter-spacing: 1.8px;
        line-height: 1.2;
        animation: tfFlicker 3.5s infinite;
    }
    .bee-status {
        font-family: 'Rajdhani', sans-serif !important;
        font-size: 0.84rem;
        font-weight: 600;
        color: #ffe866;
        letter-spacing: 0.8px;
        text-transform: uppercase;
        line-height: 1.2;
    }

    [data-testid="stChatMessage"] {
        border-radius: 14px;
        padding: 0.95rem 1.15rem;
        margin-bottom: 0.8rem;
        background: #0b0b0e !important;
        border: 1px solid rgba(255, 215, 0, 0.28) !important;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.6);
    }
    [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {
        font-family: 'Rajdhani', sans-serif !important;
        font-size: 1.06rem;
        color: #f4f4f6 !important;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
        border-bottom: 1px solid rgba(255, 215, 0, 0.25);
    }
    .stTabs [data-baseweb="tab"] {
        font-family: 'Orbitron', sans-serif !important;
        font-size: 0.85rem;
        color: #a89f68 !important;
        background: transparent;
    }
    .stTabs [aria-selected="true"] {
        color: #FFD700 !important;
        border-bottom: 2px solid #FFD700 !important;
    }

    .stButton > button {
        font-family: 'Rajdhani', sans-serif !important;
        font-size: 0.98rem;
        border-radius: 10px;
        font-weight: 700;
        letter-spacing: 0.4px;
        background: #121216 !important;
        color: #FFD700 !important;
        border: 1px solid rgba(255, 215, 0, 0.45) !important;
        transition: all 0.2s ease;
        white-space: nowrap;
        padding: 0.4rem 0.65rem;
    }
    .stButton > button:hover {
        background: #FFD700 !important;
        color: #000000 !important;
        border-color: #FFD700 !important;
        box-shadow: 0 0 14px rgba(255, 215, 0, 0.55);
    }

    .stButton > button[kind="primary"] {
        background: #FFD700 !important;
        color: #000000 !important;
        border: 1px solid #FFD700 !important;
    }
    .stButton > button[kind="primary"]:hover {
        background: #ffe866 !important;
        box-shadow: 0 0 18px rgba(255, 215, 0, 0.75);
    }

    [data-testid="stSidebar"] {
        background-color: #09090b !important;
        border-right: 1px solid rgba(255, 215, 0, 0.25) !important;
    }

    [data-testid="stChatInput"] {
        position: fixed !important;
        bottom: 1rem !important;
        z-index: 999 !important;
        width: min(880px, calc(100% - 2rem)) !important;
    }
    [data-testid="stChatInput"] > div {
        background: #0d0d11 !important;
        border: 1.5px solid #FFD700 !important;
        border-radius: 14px !important;
        box-shadow: 0 0 18px rgba(255, 215, 0, 0.2);
    }
    [data-testid="stChatInput"] textarea {
        color: #ffffff !important;
        font-family: 'Rajdhani', sans-serif !important;
        font-size: 1.05rem !important;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-top: 3.8rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-bottom: 5.8rem !important;
        }
        .bee-title {
            font-size: 1.7rem !important;
            letter-spacing: 1px !important;
        }
        .bee-subtitle {
            font-size: 0.98rem !important;
        }
        [data-testid="stChatInput"] {
            bottom: 0.5rem !important;
            left: 0.5rem !important;
            right: 0.5rem !important;
            width: calc(100% - 1rem) !important;
            transform: none !important;
        }
        .bee-header {
            padding: 6px 12px !important;
            gap: 10px !important;
        }
        [data-testid="stChatMessage"] {
            padding: 0.75rem 0.85rem !important;
        }
        .stTabs [data-baseweb="tab"] {
            font-size: 0.76rem !important;
        }
    }

    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)

# --- BUMBLEBEE AUTOBOT AVATAR ---
AVATAR_PATH = Path(__file__).resolve().parent / "bumblebee.png"
BOT_AVATAR = str(AVATAR_PATH) if AVATAR_PATH.exists() else "🤖"

if AVATAR_PATH.exists():
    img_b64 = base64.b64encode(AVATAR_PATH.read_bytes()).decode()
    FACE_HTML = f'<img class="bee-img" src="data:image/png;base64,{img_b64}" width="46" height="46" style="border-radius:10px;object-fit:contain;">'
else:
    FACE_HTML = '<span style="font-size:30px;">🤖</span>'

def bee_badge_html(status_text="Autobot Online", thinking=False):
    cls = "bee-header bee-thinking" if thinking else "bee-header"
    return (
        f'<div class="{cls}">'
        f'{FACE_HTML}'
        f'<div>'
        f'<div class="bee-name">BUMBLEBEE</div>'
        f'<div class="bee-status">{status_text}</div>'
        f'</div>'
        f'</div>'
    )

# --- AUTO-SCROLL TO LATEST RESPONSE ---
def scroll_to_bottom():
    components.html(
        """
        <script>
            setTimeout(function() {
                const main = window.parent.document.querySelector('section.main') || window.parent.document.documentElement;
                main.scrollTo({ top: main.scrollHeight, behavior: 'smooth' });
                const messages = window.parent.document.querySelectorAll('[data-testid="stChatMessage"]');
                if (messages.length > 0) {
                    messages[messages.length - 1].scrollIntoView({ behavior: 'smooth', block: 'end' });
                }
            }, 150);
        </script>
        """,
        height=0,
    )

# --- MULTI-KEY LOADER ---
def get_available_api_keys(user_key=""):
    keys = []
    if user_key and user_key.strip():
        keys.append(user_key.strip())
    for var in ["GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"]:
        val = os.getenv(var)
        if not val:
            try:
                val = st.secrets.get(var)
            except Exception:
                val = None
        if val and val.strip() and val.strip() not in keys:
            keys.append(val.strip())
    return keys

# --- SQLITE DATABASE SETUP ---
DB_FILE = "bumblebee_history.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name TEXT DEFAULT 'default',
            title TEXT,
            created_at TEXT
        )
    """)
    c.execute("PRAGMA table_info(sessions)")
    cols = [r[1] for r in c.fetchall()]
    if "user_name" not in cols:
        c.execute("ALTER TABLE sessions ADD COLUMN user_name TEXT DEFAULT 'default'")

    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            role TEXT,
            content TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.commit()
    conn.close()

def create_session(user_name, title="New Chat"):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    now = datetime.now().strftime("%d %b, %I:%M %p")
    c.execute("INSERT INTO sessions (user_name, title, created_at) VALUES (?, ?, ?)", (user_name, title, now))
    session_id = c.lastrowid
    conn.commit()
    conn.close()
    return session_id

def get_sessions(user_name):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, title, created_at FROM sessions WHERE user_name = ? ORDER BY id DESC", (user_name,))
    rows = c.fetchall()
    conn.close()
    return rows

def get_messages(session_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT role, content FROM messages WHERE session_id = ? ORDER BY id ASC", (session_id,))
    rows = c.fetchall()
    conn.close()
    return [{"role": r[0], "content": r[1]} for r in rows]

def save_message(session_id, role, content):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)", (session_id, role, content))
    conn.commit()
    conn.close()

def update_session_title(session_id, title):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    short_title = title.strip()[:35] + ("..." if len(title.strip()) > 35 else "")
    c.execute("UPDATE sessions SET title = ? WHERE id = ?", (short_title or "New Chat", session_id))
    conn.commit()
    conn.close()

def delete_session(session_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
    c.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()

init_db()

# --- HELPER: Fetch Web Page Text ---
def fetch_url_text(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ").split())
        return text[:15000]
    except Exception as e:
        return f"URL read error: {e}"

# --- PERSONA PROMPTS ---
PERSONAS = {
    "Study Buddy (Hinglish)": (
        "Tumhara naam Bumblebee hai. Tum ek friendly senior developer aur study buddy ho "
        "jo Hinglish mein short, clear aur practical jawab deta hai. Examples aur easy analogies use karo."
    ),
    "Senior Coder (DSA/Debug)": (
        "Tumhara naam Bumblebee hai. Tum ek 10x Senior Software Engineer ho. "
        "C++, Python, DSA, aur DBMS ke answers step-by-step dry run, time complexity, aur line-by-line explanation ke saath do."
    ),
    "Strict Examiner (Viva Mode)": (
        "Tumhara naam Bumblebee hai aur tum ek strict college professor ho. "
        "Student se concepts/viva questions poocho, uske jawab ko out of 10 marks do, aur galti seedha highlight karo."
    ),
    "Roaster / Funny Dost": (
        "Tumhara naam Bumblebee hai aur tum user ke ekdam witty aur funny dost ho. "
        "Hinglish mein halka roast aur masti-mazaak karte hue accurate jawab do."
    ),
}

# --- ONE-TIME NAME SETUP (Asks ONLY once, then hides from sidebar!) ---
url_user = st.query_params.get("user", "").strip()
if url_user and "saved_user_name" not in st.session_state:
    st.session_state.saved_user_name = url_user

if not st.session_state.get("saved_user_name") or st.session_state.get("changing_name", False):
    st.markdown(bee_badge_html("Autobot B-127 Initialization"), unsafe_allow_html=True)
    st.markdown('<div class="bee-title">Welcome to Bumblebee</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="bee-subtitle">Apna naam ek baar batao — agli baar se yaad rahega!</div>',
        unsafe_allow_html=True,
    )
    with st.form("name_setup_form"):
        entered_name = st.text_input(
            "Your Name / Nickname",
            value=st.session_state.get("saved_user_name", ""),
            placeholder="e.g., Tarandeep, Rahul, Manav...",
        )
        submitted = st.form_submit_button("Start Bumblebee 🚀", type="primary")
        if submitted and entered_name.strip():
            clean_name = entered_name.strip()
            st.session_state.saved_user_name = clean_name
            st.session_state.changing_name = False
            st.query_params["user"] = clean_name
            st.rerun()
    st.stop()

display_user = st.session_state.saved_user_name
user_id = display_user.lower()

# Sync user session history
if st.session_state.get("last_user_id") != user_id:
    st.session_state.last_user_id = user_id
    user_sessions = get_sessions(user_id)
    if user_sessions:
        st.session_state.current_session_id = user_sessions[0][0]
    else:
        st.session_state.current_session_id = create_session(user_id, "New Chat")

st.session_state.messages = get_messages(st.session_state.current_session_id)

# --- SIDEBAR (No name box here; clean buttons + Rename Chat + Change Name at very bottom!) ---
with st.sidebar:
    st.markdown(bee_badge_html(f"User: {display_user}"), unsafe_allow_html=True)

    if st.button("➕ New Chat", use_container_width=True, type="primary"):
        st.session_state.current_session_id = create_session(user_id, "New Chat")
        st.rerun()

    st.divider()
    st.caption(f"RECENT CHATS • {display_user.upper()}")
    sessions = get_sessions(user_id)
    for s_id, s_title, s_time in sessions[:10]:
        col1, col2, col3 = st.columns([4, 1, 1])
        with col1:
            is_active = s_id == st.session_state.current_session_id
            label = f"🟡 {s_title}" if is_active else s_title
            if st.button(label, key=f"sess_{s_id}", use_container_width=True):
                st.session_state.current_session_id = s_id
                st.rerun()
        with col2:
            if st.button("✏️", key=f"ren_{s_id}", help="Rename chat"):
                st.session_state.renaming_session_id = s_id
                st.rerun()
        with col3:
            if st.button("🗑️", key=f"del_{s_id}", help="Delete chat"):
                delete_session(s_id)
                rem = get_sessions(user_id)
                st.session_state.current_session_id = rem[0][0] if rem else create_session(user_id, "New Chat")
                st.rerun()

        # Inline rename box when user clicks ✏️
        if st.session_state.get("renaming_session_id") == s_id:
            new_t = st.text_input("New chat name:", value=s_title, key=f"new_title_{s_id}")
            r_col1, r_col2 = st.columns(2)
            with r_col1:
                if st.button("Save", key=f"save_ren_{s_id}", use_container_width=True):
                    update_session_title(s_id, new_t)
                    st.session_state.renaming_session_id = None
                    st.rerun()
            with r_col2:
                if st.button("Cancel", key=f"cancel_ren_{s_id}", use_container_width=True):
                    st.session_state.renaming_session_id = None
                    st.rerun()

    st.divider()

    with st.expander("⚙️ Model & Tools", expanded=True):
        persona_choice = st.selectbox("Persona Mode", list(PERSONAS.keys()), index=0)
        model_choice = st.selectbox(
            "Brain Model",
            ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"],
            index=0,
        )
        use_search = st.toggle("Live Google Search 🌐", value=False)
        use_code = st.toggle("Code Execution 🐍", value=False)
        use_tts = st.toggle("Voice Reply 🔊", value=False)

    with st.expander("🔑 Custom API Key (Optional)", expanded=False):
        custom_api_key = st.text_input(
            "Apni Gemini Key daalo (agar limit hit ho)",
            type="password",
            help="Free key aistudio.google.com se milti hai.",
        )

    with st.expander("📎 Attach Files / Link", expanded=False):
        uploaded_pdf = st.file_uploader("Upload PDF", type="pdf")
        pdf_bytes = None
        if uploaded_pdf is not None:
            pdf_bytes = uploaded_pdf.getvalue()
            try:
                reader = PdfReader(uploaded_pdf)
                st.success(f"PDF Ready ({len(reader.pages)} pages)")
            except Exception:
                st.success("PDF Loaded!")

        uploaded_img = st.file_uploader("Upload Image", type=["png", "jpg", "jpeg"])
        if uploaded_img is not None:
            img_preview = Image.open(uploaded_img)
            st.image(img_preview, caption="Attached", use_container_width=True)

        url_input = st.text_input("🔗 Web URL (optional)")

    with st.expander("🎤 Voice Input", expanded=False):
        audio_input = st.audio_input("Record sawaal")
        send_voice = st.button("Send Voice 📤", use_container_width=True) if audio_input else False

    st.divider()
    st.caption("QUICK STUDY TOOLS")
    quiz_btn = st.button("📝 Generate Quiz", use_container_width=True)
    flash_btn = st.button("🃏 Make Flashcards", use_container_width=True)
    eli5_btn = st.button("👶 Explain Like I'm 5", use_container_width=True)

    if st.session_state.messages:
        chat_text = ""
        for m in st.session_state.messages:
            role_label = display_user if m["role"] == "user" else "Bumblebee"
            chat_text += f"{role_label}: {m['content']}\n\n---\n\n"
        st.download_button(
            label="💾 Export Chat (.md)",
            data=chat_text,
            file_name=f"bumblebee_{user_id}_chat.md",
            mime="text/markdown",
            use_container_width=True,
        )

    # Single button at the very bottom to change name
    st.divider()
    if st.button("🔄 Change Name", use_container_width=True):
        st.session_state.changing_name = True
        st.rerun()

# --- API KEY AVAILABILITY CHECK ---
available_keys = get_available_api_keys(custom_api_key)
if not available_keys:
    st.warning("⚠️ Koi API Key nahi mili! `.env` / Secrets mein `GEMINI_API_KEY` set karo ya sidebar mein apni key daalo.")

# --- CLEAN 2 TABS ---
tab_chat, tab_img = st.tabs(["💬 Chat & Study", "🎨 Image Studio"])

# ==========================================================
# TAB 1: CHAT & STUDY
# ==========================================================
quick_prompt = None
with tab_chat:
    if not st.session_state.messages:
        st.markdown(bee_badge_html("Systems Ready • Autobots Roll Out"), unsafe_allow_html=True)
        st.markdown(f'<div class="bee-title">Hello, {display_user}</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="bee-subtitle">Aaj kya padhna hai ya code karna hai?</div>',
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("🧠 Explain a DSA topic", use_container_width=True):
                quick_prompt = "Mujhe Quicksort ka working ek simple example aur step-by-step dry run ke saath Hinglish mein samjhao."
        with c2:
            if st.button("📝 Viva Prep (5 Qs)", use_container_width=True):
                quick_prompt = "DBMS aur OOP se 5 tricky viva questions poocho, answers abhi mat dena."
        with c3:
            if st.button("🐍 Debug / Write Python", use_container_width=True):
                quick_prompt = "Python mein ek clean, beginner-friendly explanation do ki API kaise kaam karti hai with code example."
    else:
        for msg in st.session_state.messages:
            avatar = USER_AVATAR if msg["role"] == "user" else BOT_AVATAR
            with st.chat_message(msg["role"], avatar=avatar):
                if msg["role"] == "assistant":
                    st.markdown(bee_badge_html("Response"), unsafe_allow_html=True)
                st.markdown(msg["content"])

# ==========================================================
# TAB 2: IMAGE STUDIO
# ==========================================================
with tab_img:
    st.markdown('<div class="bee-title">Image Studio</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="bee-subtitle">Apna idea likho — Bumblebee use HD pro prompt mein badal kar instant links dega.</div>',
        unsafe_allow_html=True,
    )

    img_prompt = st.text_area(
        "What do you want to create?",
        placeholder="Example: A futuristic cyberpunk street at night, neon lights, rain reflections, photorealistic, 4k",
        height=110,
    )

    if st.button("✨ Enhance Prompt & Open Image", type="primary"):
        if not img_prompt.strip():
            st.warning("Pehle koi prompt likho!")
        elif not available_keys:
            st.error("API Key nahi mili! `.env` ya sidebar mein apni key daalo.")
        else:
            with st.spinner("Pro image prompt taiyaar ho raha hai..."):
                better_prompt = None
                for k in available_keys:
                    try:
                        client = genai.Client(api_key=k)
                        enhance_res = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=(
                                f"Rewrite this into one short, vivid, photorealistic English image prompt "
                                f"(max 25 words, no quotes): {img_prompt.strip()}"
                            ),
                        )
                        better_prompt = enhance_res.text.strip()
                        break
                    except Exception:
                        continue

                if better_prompt:
                    encoded_prompt = urllib.parse.quote(better_prompt)
                    st.success("Pro prompt ready!")
                    st.code(better_prompt, language=None)
                    pollinations_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true"
                    craiyon_url = f"https://www.craiyon.com/?prompt={encoded_prompt}"
                    col1, col2 = st.columns(2)
                    with col1:
                        st.link_button("🖼️ Open Image (Fast)", pollinations_url, use_container_width=True)
                    with col2:
                        st.link_button("🎨 Open on Craiyon", craiyon_url, use_container_width=True)
                else:
                    st.error("Saari API keys par limit hit hai. Thodi der baad try karo ya apni custom key daalo.")

# ==========================================================
# BOTTOM-FIXED CHAT INPUT (Outside Tabs!)
# ==========================================================
text_prompt = st.chat_input("Ask Bumblebee...")

auto_prompt = None
if quiz_btn:
    auto_prompt = (
        "Jo bhi PDF/link/context diya hai (ya last chat topic par), "
        "uske 5 important Viva / MCQ questions banao aur neeche short answer key do."
    )
elif flash_btn:
    auto_prompt = (
        "Diye gaye notes/context (ya last topic) se 5 crisp revision Flashcards banao. "
        "Format: **Front (Question/Term):** ... | **Back (Short Answer):** ..."
    )
elif eli5_btn:
    auto_prompt = (
        "Diye gaye PDF/link/context (ya last chat topic) ko aise samjhao jaise main 5 saal ka baccha hoon — "
        "bilkul simple Hinglish aur 1 mast real-life example ke saath!"
    )

final_prompt = text_prompt or auto_prompt or quick_prompt
user_triggered = bool(final_prompt or send_voice)

if user_triggered:
    if not available_keys:
        st.error("API Key nahi mili! `.env` / Secrets check karo ya sidebar mein apni key daalo.")
        st.stop()

    display_text = final_prompt if final_prompt else "🎤 [Voice Message]"
    with tab_chat:
        with st.chat_message("user", avatar=USER_AVATAR):
            st.markdown(display_text)
            if send_voice and audio_input:
                st.audio(audio_input.getvalue(), format="audio/wav")

    save_message(st.session_state.current_session_id, "user", display_text)
    if len(st.session_state.messages) == 0:
        update_session_title(st.session_state.current_session_id, display_text)

    history = []
    for m in st.session_state.messages:
        role = "user" if m["role"] == "user" else "model"
        history.append(
            types.Content(role=role, parts=[types.Part.from_text(text=m["content"])])
        )

    current_parts = []
    if final_prompt:
        current_parts.append(types.Part.from_text(text=final_prompt))
    if send_voice and audio_input is not None:
        current_parts.append(
            types.Part.from_bytes(data=audio_input.getvalue(), mime_type="audio/wav")
        )
        if not final_prompt:
            current_parts.append(
                types.Part.from_text(text="Is voice message ko sun kar Hinglish mein jawab do.")
            )
    if uploaded_img is not None:
        current_parts.append(
            types.Part.from_bytes(data=uploaded_img.getvalue(), mime_type=uploaded_img.type)
        )
    if pdf_bytes is not None:
        current_parts.append(
            types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf")
        )
    if url_input.strip():
        web_text = fetch_url_text(url_input.strip())
        current_parts.append(
            types.Part.from_text(text=f"\n\n[Web Page Content from {url_input}]:\n{web_text}")
        )

    history.append(types.Content(role="user", parts=current_parts))

    instructions = (
        PERSONAS[persona_choice]
        + f" User ka naam {display_user} hai."
        + " Agar koi PDF, image, ya web page content diya hai, toh uske har detail ko dhyan se padh kar exact jawab do."
    )

    tools_list = []
    if use_search:
        tools_list.append(types.Tool(google_search=types.GoogleSearch()))
    if use_code:
        tools_list.append(types.Tool(code_execution=types.ToolCodeExecution()))

    with tab_chat:
        with st.chat_message("assistant", avatar=BOT_AVATAR):
            badge_placeholder = st.empty()
            badge_placeholder.markdown(
                bee_badge_html("Thinking & Responding...", thinking=True),
                unsafe_allow_html=True,
            )
            placeholder = st.empty()
            full_reply = ""
            used_fallback = False
            last_error = None

            for api_k in available_keys:
                try:
                    client = genai.Client(api_key=api_k)
                    config_args = types.GenerateContentConfig(
                        system_instruction=instructions,
                        tools=tools_list if tools_list else None,
                    )
                    response_stream = client.models.generate_content_stream(
                        model=model_choice,
                        contents=history,
                        config=config_args,
                    )
                    for chunk in response_stream:
                        if chunk.text:
                            full_reply += chunk.text
                            placeholder.markdown(full_reply + "▌")
                    break
                except Exception as e:
                    last_error = e
                    if ("429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)) and tools_list:
                        used_fallback = True
                        try:
                            fallback_config = types.GenerateContentConfig(
                                system_instruction=instructions,
                                tools=None,
                            )
                            response_stream = client.models.generate_content_stream(
                                model="gemini-3.5-flash-lite",
                                contents=history,
                                config=fallback_config,
                            )
                            full_reply = ""
                            for chunk in response_stream:
                                if chunk.text:
                                    full_reply += chunk.text
                                    placeholder.markdown(full_reply + "▌")
                            break
                        except Exception as e2:
                            last_error = e2
                            continue
                    continue

            if full_reply:
                placeholder.markdown(full_reply)
                if used_fallback:
                    st.caption("ℹ️ Live Search limit hit thi, isliye normal mode (gemini-3.5-flash-lite) se jawab diya.")
                badge_placeholder.markdown(
                    bee_badge_html("Autobot Response Ready", thinking=False),
                    unsafe_allow_html=True,
                )

                save_message(st.session_state.current_session_id, "assistant", full_reply)
                scroll_to_bottom()

                if use_tts and full_reply.strip():
                    try:
                        clean_text = full_reply.replace("*", "").replace("#", "")[:1000]
                        tts = gTTS(text=clean_text, lang="hi")
                        audio_fp = io.BytesIO()
                        tts.write_to_fp(audio_fp)
                        audio_fp.seek(0)
                        st.audio(audio_fp, format="audio/mp3")
                    except Exception:
                        st.caption("Audio generate nahi ho paya.")
            else:
                badge_placeholder.markdown(
                    bee_badge_html("System Alert", thinking=False),
                    unsafe_allow_html=True,
                )
                placeholder.error(f"Error aaya: {last_error}")
                st.info("Tip: Sidebar ke 'Custom API Key' mein apni free key daal kar ya model badal kar try karo.")
