"""
app.py - LinguaPulse: agentic AI English tutor (Groq + Streamlit)
Contains the neon theme, shared UI parts and all pages. The "brain" is in backend.py.
Run locally:  streamlit run app.py
"""

import html
import os
import sys
import traceback

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # find backend.py

st.set_page_config(page_title="LinguaPulse · AI English Tutor", page_icon="⚡",
                   layout="wide", initial_sidebar_state="collapsed")

import backend                                                   # noqa: E402
from backend import (APP_NAME, TAGLINE, CHAT_MODELS, GOALS, LEVELS,  # noqa: E402
                     TTS_VOICES, CHAT_HISTORY_TURNS, get_api_key)

# short names used in the page code below
llm = memory = prompts = agent = audio = materials = backend


# ======================================================================
# NEON THEME (CSS)
# ======================================================================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Inter:wght@400;500;600;700&family=Noto+Nastaliq+Urdu&display=swap');

/* High-contrast dark navy theme: neon blue is used only for accents (borders, titles, buttons) */
:root{
  --bg:#0a0f24; --panel:#121a38; --panel2:#18224a; --line:#2b4a86;
  --neon:#38d9ff; --neon2:#4f8bff; --text:#f4f7ff; --muted:#c3cee6;
  --good:#3ee6a8; --bad:#ff7088;
  --glow:0 0 14px rgba(56,217,255,.30);
}

/* Solid dark background everywhere (works even without .streamlit/config.toml) */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
[data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottomBlockContainer"]{
  background:var(--bg) !important;
}
[data-testid="stAppViewContainer"], [data-testid="stSidebar"]{color:var(--text);}
[data-testid="stAppViewContainer"] p, [data-testid="stAppViewContainer"] li,
[data-testid="stAppViewContainer"] span, [data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] h1, [data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3, [data-testid="stAppViewContainer"] h4,
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] h4{
  color:var(--text);
}
html, body, [class*="css"], .stMarkdown, p, li, label, input, textarea, button{
  font-family:'Inter','Noto Nastaliq Urdu',sans-serif;
}
.block-container{max-width:1150px; padding-top:4.2rem; padding-bottom:5rem;}
.stMarkdown p, .stMarkdown li{unicode-bidi:plaintext; text-align:start; line-height:1.75; font-size:1rem;}
.stMarkdown strong{color:#ffffff;}
.stMarkdown a{color:var(--neon) !important;}
.stMarkdown code{background:#1d2a57; color:#9fe9ff; padding:1px 6px; border-radius:6px;}
.stMarkdown blockquote{border-left:3px solid var(--neon); color:var(--text);}

/* Hero */
.hero{
  border-radius:20px; padding:26px 30px; margin-bottom:22px;
  background:linear-gradient(135deg, #111a3d 0%, #142457 100%);
  border:1px solid var(--line); border-top:3px solid var(--neon); box-shadow:var(--glow);
}
.hero .kicker{font-size:.8rem; letter-spacing:.2em; text-transform:uppercase; color:var(--neon) !important; font-weight:700;}
.hero h1{font-family:'Orbitron',sans-serif; font-size:2rem; margin:.35rem 0 .45rem 0; line-height:1.2; color:#ffffff !important;}
.hero p{color:var(--muted) !important; margin:0; font-size:1.02rem; max-width:760px;}

/* Cards */
.card{
  background:var(--panel); border:1px solid var(--line); border-radius:16px; padding:18px 20px;
  min-height:165px; box-sizing:border-box; display:flex; flex-direction:column; overflow:hidden;
  margin-bottom:10px; transition:border-color .15s ease, box-shadow .15s ease;
}
.card:hover{border-color:var(--neon); box-shadow:var(--glow);}
.card .icon{font-size:1.7rem;}
.card h4{margin:.4rem 0 .35rem 0 !important; padding:0 !important; font-size:1.15rem !important; color:#ffffff !important; font-weight:700;}
.card p{color:var(--muted) !important; font-size:.95rem; margin:0; line-height:1.45;
  }

/* Stat tiles */
.stat{background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:14px 16px; text-align:center;}
.stat .num{font-family:'Orbitron',sans-serif; font-size:1.7rem; color:var(--neon) !important;}
.stat .lbl{color:var(--muted) !important; font-size:.8rem; letter-spacing:.06em; text-transform:uppercase;}

/* Score ring */
.ring{
  width:118px; height:118px; border-radius:50%; margin:auto; display:flex; align-items:center; justify-content:center;
  background:conic-gradient(var(--neon) calc(var(--p)*1%), #263460 0);
}
.ring span{
  width:92px; height:92px; border-radius:50%; background:var(--bg); display:flex; align-items:center; justify-content:center;
  font-family:'Orbitron',sans-serif; font-size:1.6rem; color:#ffffff !important;
}

/* Section titles + pills */
.section{font-family:'Orbitron',sans-serif; font-size:1rem; letter-spacing:.06em; color:var(--neon) !important; margin:20px 0 10px 0;}
.pill{display:inline-block; padding:3px 11px; border-radius:999px; font-size:.8rem; margin:2px 4px 2px 0;
  border:1px solid var(--line); background:var(--panel2); color:var(--text) !important;}

/* Corrections */
.fix{border-left:3px solid var(--neon); background:var(--panel); border-radius:10px; padding:10px 14px; margin:8px 0;}
.fix .bad{color:var(--bad) !important; text-decoration:line-through;}
.fix .good{color:var(--good) !important; font-weight:600;}
.fix .why{color:var(--muted) !important; font-size:.9rem;}

/* Sources */
.src{font-size:.88rem; padding:7px 10px; border-radius:10px; background:var(--panel); margin:4px 0; border:1px solid var(--line);}
.src a{color:var(--neon) !important; text-decoration:none;}

/* Buttons: dark with neon border; primary = neon with dark text */
.stButton>button, .stDownloadButton>button, .stFormSubmitButton>button{
  border-radius:12px; border:1px solid var(--neon2) !important; color:#ffffff !important; font-weight:600;
  background:var(--panel2) !important; transition:all .15s ease;
}
.stButton>button p, .stFormSubmitButton>button p{color:#ffffff !important;}
.stButton>button:hover, .stFormSubmitButton>button:hover{border-color:var(--neon) !important; box-shadow:var(--glow);}
.stButton>button[kind="primary"], .stFormSubmitButton>button[kind="primary"]{
  background:var(--neon) !important; border:none !important;
}
.stButton>button[kind="primary"] p, .stFormSubmitButton>button[kind="primary"] p{color:#06122a !important; font-weight:700;}

/* Inputs */
.stTextArea textarea, .stTextInput input, [data-baseweb="select"]>div, [data-testid="stChatInput"] textarea{
  background:#0f1733 !important; border:1px solid var(--line) !important; border-radius:12px !important; color:var(--text) !important;
}
.stTextArea textarea::placeholder, .stTextInput input::placeholder, [data-testid="stChatInput"] textarea::placeholder{color:#8f9dbb !important;}
.stTextArea textarea:focus, .stTextInput input:focus{border-color:var(--neon) !important;}
[data-testid="stChatInput"]{background:#0f1733 !important; border-radius:14px;}

/* Dropdown menus */
[data-baseweb="popover"] ul, [data-baseweb="menu"]{background:#121a38 !important;}
[data-baseweb="popover"] li, [data-baseweb="menu"] li{color:var(--text) !important;}
[data-baseweb="popover"] li:hover{background:#1d2a57 !important;}

/* Tabs */
.stTabs [data-baseweb="tab-list"]{gap:6px;}
.stTabs [data-baseweb="tab"]{background:var(--panel); border-radius:10px; padding:6px 14px; border:1px solid var(--line);}
.stTabs [data-baseweb="tab"] p{color:var(--muted) !important;}
.stTabs [aria-selected="true"]{border-color:var(--neon) !important;}
.stTabs [aria-selected="true"] p{color:#ffffff !important;}

/* Chat */
[data-testid="stChatMessage"]{background:var(--panel); border:1px solid var(--line); border-radius:14px; padding:12px 16px;}

/* Expanders, alerts, status */
[data-testid="stExpander"]{border:1px solid var(--line) !important; border-radius:14px; background:var(--panel) !important;}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p{color:var(--text) !important;}
[data-testid="stAlert"] p{color:var(--text) !important;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p{color:var(--muted) !important;}

/* Sidebar */
section[data-testid="stSidebar"]{background:#0c1430 !important; border-right:1px solid var(--line);}
[data-testid="stSidebarNav"] a span{color:var(--text) !important;}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:#1d2a57 !important; border-left:3px solid var(--neon);}
.memory{font-size:.86rem; color:var(--muted) !important; background:var(--panel); border:1px dashed var(--line); border-radius:12px; padding:10px 12px;}

/* File uploader & audio input */
[data-testid="stFileUploaderDropzone"]{background:var(--panel) !important; border:1px dashed var(--line) !important;}
[data-testid="stFileUploaderDropzone"] span, [data-testid="stFileUploaderDropzone"] small{color:var(--muted) !important;}

/* Top-right toolbar (Share, star, GitHub, ⋮ menu) and sidebar arrows: make them clearly visible */
[data-testid="stHeader"]{border-bottom:1px solid var(--line);}
[data-testid="stToolbar"] button, [data-testid="stToolbar"] a,
[data-testid="stHeader"] button, [data-testid="stHeader"] a,
[data-testid="stMainMenu"] button, [data-testid="stAppDeployButton"] button{
  color:var(--neon) !important; opacity:1 !important;
  background:linear-gradient(135deg,#16224d,#1d2f6b) !important; border:1px solid var(--neon) !important;
  border-radius:10px !important; box-shadow:0 0 10px rgba(56,217,255,.25);
}
[data-testid="stToolbar"] button:hover, [data-testid="stHeader"] button:hover,
[data-testid="stToolbar"] a:hover, [data-testid="stHeader"] a:hover{border-color:var(--neon) !important; box-shadow:var(--glow);}
[data-testid="stToolbar"] svg, [data-testid="stHeader"] svg, [data-testid="stMainMenu"] svg{
  color:var(--neon) !important; fill:currentColor; opacity:1 !important;
}
[data-testid="stToolbar"] span, [data-testid="stToolbar"] p, [data-testid="stHeader"] span{color:var(--neon) !important; font-weight:600;}
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapsedControl"] button{
  color:var(--bg) !important; background:var(--neon) !important; border-radius:10px !important; opacity:1 !important;
}
[data-testid="stExpandSidebarButton"] svg, [data-testid="stSidebarCollapseButton"] svg,
[data-testid="stSidebarCollapsedControl"] svg{color:var(--bg) !important; fill:currentColor;}
[data-testid="stSidebarCollapseButton"]{visibility:visible !important; opacity:1 !important;}
/* menus opened from the ⋮ button */
[data-testid="stMainMenuPopover"], [data-testid="stMainMenuList"]{background:#121a38 !important;}
[data-testid="stMainMenuPopover"] *, [data-testid="stMainMenuList"] *{color:var(--text) !important;}

/* App bar */
.stats{display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:6px;}
.st-key-appbar{
  position:relative; z-index:50; background:#0d1430;
  border:1px solid var(--line); border-radius:16px; padding:8px 12px; margin-bottom:14px; flex-wrap:nowrap !important;
}
.st-key-appbar .brand{font-family:'Orbitron',sans-serif; font-weight:800; font-size:1.15rem; color:#ffffff;
  text-shadow:0 0 10px rgba(56,217,255,.55); white-space:nowrap;}
.st-key-appbar > div:first-child{flex:1 1 auto !important; min-width:0 !important;}
.st-key-appbar [data-testid="stMarkdownContainer"], .st-key-appbar [data-testid="stMarkdownContainer"] div{margin:0 !important; padding:0 !important;}
.st-key-appbar .brand{display:block; line-height:1.5; overflow:hidden; text-overflow:ellipsis;}
[data-testid="stPopover"] button{
  background:var(--panel2) !important; border:1px solid var(--neon) !important; border-radius:12px !important;
  color:#ffffff !important; min-height:42px; font-weight:600;
}
[data-testid="stPopover"] button p{color:#ffffff !important;}
[data-testid="stPopover"] button:hover{box-shadow:var(--glow);}
[data-testid="stPopoverBody"]{background:#121a38 !important; border:1px solid var(--line) !important; border-radius:14px !important;}
[data-testid="stPopoverBody"] *{color:var(--text);}
[data-testid="stPageLink"] a{border-radius:10px; padding:8px 10px; border:1px solid transparent;}
[data-testid="stPageLink"] a:hover{background:#1d2a57 !important; border-color:var(--line);}
[data-testid="stPageLink"] a span, [data-testid="stPageLink"] a p{color:var(--text) !important; font-size:1rem;}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"]{display:none !important;}

footer{visibility:hidden;}

/* Mobile */
@media (max-width: 768px){
  .stats{grid-template-columns:repeat(2,1fr); gap:10px;}
  .block-container{padding-top:3.8rem !important;}
  .st-key-appbar{padding:6px 8px;}
  .st-key-appbar .brand{font-size:.95rem;}
  [data-testid="stPopover"] button{min-height:40px; padding:4px 10px;}
  /* iPhone: 16px text stops Safari zooming in when you tap a box */
  input, textarea, select, .stTextArea textarea, .stTextInput input, [data-testid="stChatInput"] textarea{font-size:16px !important;}
  .stButton>button, .stFormSubmitButton>button{min-height:46px;}            /* easy to tap */
  .stat .num{font-size:1.35rem;} .stat{padding:10px 8px;}
  .card{padding:14px 16px;}
  [data-testid="stChatMessage"]{padding:10px 12px;}
  .block-container{padding-bottom:7rem;}                                     /* room above the chat box */
  .hero{padding:18px 16px;}
  .hero h1{font-size:1.4rem;}
  .block-container{padding-left:.8rem; padding-right:.8rem;}
  .ring{width:96px; height:96px;} .ring span{width:74px; height:74px; font-size:1.25rem;}
}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ======================================================================
# SHARED UI COMPONENTS
# ======================================================================
def esc(text) -> str:
    return html.escape("" if text is None else str(text))


def hero(kicker: str, title: str, subtitle: str):
    st.markdown(f"""<div class="hero"><div class="kicker">{esc(kicker)}</div>
<h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>""", unsafe_allow_html=True)


def section(title: str):
    st.markdown(f"<div class='section'>{esc(title)}</div>", unsafe_allow_html=True)


def card(icon: str, title: str, text: str):
    st.markdown(f"<div class='card'><div class='icon'>{icon}</div><h4>{esc(title)}</h4>"
                f"<p>{esc(text)}</p></div>", unsafe_allow_html=True)


def stat(value, label: str):
    st.markdown(f"<div class='stat'><div class='num'>{esc(value)}</div>"
                f"<div class='lbl'>{esc(label)}</div></div>", unsafe_allow_html=True)


def score_ring(score, label="Overall"):
    p = max(0, min(100, int(score or 0)))
    st.markdown(f"<div class='ring' style='--p:{p}'><span>{p}</span></div>"
                f"<p style='text-align:center;color:#c3cee6;margin-top:6px'>{esc(label)}</p>",
                unsafe_allow_html=True)


def subscores(scores: dict):
    if not scores:
        return
    cols = st.columns(len(scores))
    for col, (name, val) in zip(cols, scores.items()):
        with col:
            st.markdown(f"**{name.replace('_', ' ').title()}**")
            st.progress(min(1.0, max(0.0, float(val) / 10)), text=f"{val}/10")


def pills(items):
    if items:
        st.markdown("".join(f"<span class='pill'>{esc(i)}</span>" for i in items),
                    unsafe_allow_html=True)


def corrections(items):
    for c in items or []:
        st.markdown(
            f"<div class='fix'><span class='bad'>{esc(c.get('original'))}</span> → "
            f"<span class='good'>{esc(c.get('corrected'))}</span>"
            f"<div class='why'>{esc(c.get('explanation'))}</div></div>", unsafe_allow_html=True)


def sources(items):
    if not items:
        return
    with st.expander(f"🔗 Sources used ({len(items)})"):
        for s in items:
            title = esc(s.get("title") or s.get("url"))
            url = s.get("url")
            link = f"<a href='{esc(url)}' target='_blank'>{title}</a>" if url else title
            st.markdown(f"<div class='src'>{link}</div>", unsafe_allow_html=True)


def speak_button(text: str, key: str, label="🔊 Listen"):
    """Button that turns text into speech; audio is kept in the session so it plays after reruns."""
    store = f"_audio_{key}"
    if st.button(label, key=f"btn_{key}"):
        with st.spinner("Generating voice…"):
            try:
                st.session_state[store] = audio.text_to_speech(text, st.session_state.voice)
            except Exception as e:
                traceback.print_exc()
                st.error(f"Voice failed: {e}")
    if store in st.session_state:
        data, mime = st.session_state[store]
        st.audio(data, format=mime)


def quiz(questions, key: str, skill: str = "Quiz"):
    """Interactive multiple-choice quiz with scoring and explanations."""
    result_key = f"_quiz_result_{key}"
    with st.form(f"form_{key}"):
        answers = []
        for i, q in enumerate(questions):
            st.markdown(f"**Q{i + 1}. {q.get('question', '')}**")
            answers.append(st.radio("Choose one", q.get("options", []), index=None,
                                    key=f"{key}_q{i}", label_visibility="collapsed"))
        submitted = st.form_submit_button("✅ Check answers", type="primary")
    if submitted:
        correct = sum(1 for q, a in zip(questions, answers)
                      if a is not None and q["options"].index(a) == int(q.get("answer_index", -1)))
        score = round(100 * correct / max(1, len(questions)))
        st.session_state[result_key] = {"answers": answers, "score": score, "correct": correct}
        memory.log_score(skill, score)

    res = st.session_state.get(result_key)
    if res:
        c1, c2 = st.columns([1, 3])
        with c1:
            score_ring(res["score"], f"{res['correct']}/{len(questions)} correct")
        with c2:
            for i, (q, a) in enumerate(zip(questions, res["answers"])):
                right = q["options"][int(q.get("answer_index", 0))]
                ok = a == right
                st.markdown(f"{'✅' if ok else '❌'} **Q{i + 1}** — correct answer: **{right}**  \n"
                            f"<span style='color:#c3cee6'>{esc(q.get('explanation'))}</span>",
                            unsafe_allow_html=True)


def need_key() -> bool:
    """Shows a friendly message when no API key is configured."""
    if get_api_key():
        return False
    st.warning("Add your Groq API key in the sidebar (or GROQ_API_KEY on Render) to start.")
    return True


def run_system_check():
    """Tests key, Groq chat, JSON, tools, voice and web search; shows ✅/❌ with the reason."""
    import sys as _sys

    def show(name, fn):
        try:
            detail = fn()
            st.success(f"✅ {name}" + (f": {detail}" if detail else ""))
        except Exception as e:
            traceback.print_exc()
            st.error(f"❌ {name}: {type(e).__name__}: {str(e)[:300]}")

    key = get_api_key()
    st.write(f"Python {_sys.version.split()[0]} · Streamlit {st.__version__}")
    if not key:
        st.error("❌ API key: not found. Add GROQ_API_KEY in Settings → Secrets.")
        return
    st.success(f"✅ API key found ({key[:4]}…{key[-4:]}, {len(key)} characters)")
    show("Groq chat", lambda: backend.chat([{"role": "user", "content": "Say OK"}], max_tokens=50)[:40])
    show("Groq JSON", lambda: str(backend.chat_json([{"role": "user", "content": 'Return JSON {"ok": true}'}])))
    show("Agent tools", lambda: (backend.chat_with_tools(
        [{"role": "user", "content": "Look up the word 'happy' in the dictionary."}],
        backend.get_schemas()).tool_calls and "model called a tool") or "model answered without tools")
    def _search():
        text, found = backend.web_search("present perfect tense")
        if not found:
            raise RuntimeError(text[:200])
        return f"{len(found)} results"
    show("Web search", _search)
    show("Voice (Groq)", lambda: f"{len(backend._groq_tts('Hello there.', st.session_state.voice))} bytes")
    show("Voice (backup)", lambda: f"{len(backend._gtts('Hello there.'))} bytes")


# ======================================================================
# PAGE: HOME
# ======================================================================
def page_home():
    hero("AI English Tutor", APP_NAME, TAGLINE + ". Learn from the web or your own notes — "
            "your tutor remembers your level, scores and mistakes during this session.")

    s = st.session_state
    avg = [v for v in (memory.skill_average(k) for k in ("Writing", "Speaking", "Listening", "Quiz")) if v]
    tiles = [(s.activity, "Activities"), (len(s.lessons), "Lessons"),
             (round(sum(avg) / len(avg)) if avg else "—", "Avg score"), (len(s.mistakes), "Mistakes")]
    st.markdown("<div class='stats'>" + "".join(
        f"<div class='stat'><div class='num'>{esc(v)}</div><div class='lbl'>{esc(l)}</div></div>"
        for v, l in tiles) + "</div>", unsafe_allow_html=True)

    section("CHOOSE YOUR PRACTICE")
    features = [
        ("💬", "AI Tutor", "tutor", "Ask any English question. Nova searches the web and your notes."),
        ("📘", "Lessons", "lessons", "Learn any grammar or vocabulary topic, then take a short quiz."),
        ("✍️", "Writing Coach", "writing", "Write emails, essays or IELTS tasks and get scores and fixes."),
        ("🎙️", "Speaking Coach", "speaking", "Record your answer and get fluency and grammar feedback."),
        ("🎧", "Listening Lab", "listening", "Listen to AI dialogues and answer comprehension questions."),
        ("📂", "My Materials", "materials", "Upload PDFs, Word files or notes for the tutor to teach from."),
    ]
    for row in (features[:3], features[3:]):
        cols = st.columns(3)
        for col, (icon, title, page_key, text) in zip(cols, row):
            with col:
                card(icon, title, text)
                if st.button("Open →", key=f"open_{page_key}", width="stretch"):
                    st.switch_page(PAGES[page_key])
        st.write("")

    section("SESSION PROGRESS")
    if s.scores:
        st.line_chart({"Score": [x["score"] for x in s.scores]}, height=220, color="#38d9ff")
        st.caption("Scores this session: " + ", ".join(f"{x['skill']} {x['score']:.0f}" for x in s.scores[-8:]))
    else:
        st.info("Complete a writing, speaking, listening or quiz activity to see your progress here.")

    if s.mistakes:
        section("MISTAKES TO REVISIT")
        corrections(s.mistakes[-5:])


# ======================================================================
# PAGE: TUTOR
# ======================================================================
STARTERS = [
    "What is the difference between 'since' and 'for'?",
    "Teach me 10 useful phrasal verbs for the office",
    "Check my sentence: She don't like to went there.",
    "How can I improve my IELTS speaking score?",
]


def page_tutor():
    hero("Agentic Tutor", "Chat with Nova",
            "Nova decides when to search the web, read lesson pages, check the dictionary or "
            "look inside your uploaded notes.")

    c1, c2 = st.columns(2)
    use_web = c1.toggle("🌐 Allow web search", value=True)
    use_mat = c2.toggle("📄 Use my materials", value=bool(st.session_state.materials),
                        disabled=not st.session_state.materials)

    if not st.session_state.chat:
        section("TRY ASKING")
        cols = st.columns(2)
        for i, q in enumerate(STARTERS):
            if cols[i % 2].button(q, key=f"starter_{i}", width="stretch"):
                st.session_state._pending_chat = q
                st.rerun()

    for i, m in enumerate(st.session_state.chat):
        with st.chat_message(m["role"], avatar="🧑‍🎓" if m["role"] == "user" else "🤖"):
            st.markdown(m["content"])
            if m["role"] == "assistant":
                sources(m.get("sources"))
                if i == len(st.session_state.chat) - 1:
                    speak_button(m["content"][:1500], key=f"chat_{i}", label="🔊 Read aloud")

    typed = st.chat_input("Ask Nova anything about English…")
    question = typed or st.session_state.pop("_pending_chat", None)
    if not question or need_key():
        return

    history = memory.recent_chat(CHAT_HISTORY_TURNS)
    memory.add_chat("user", question)
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(question)

    with st.chat_message("assistant", avatar="🤖"):
        try:
            with st.status("Nova is thinking…", expanded=False) as status:
                def on_step(label, detail):
                    status.update(label=f"{label}…")
                    st.write(f"{label}: *{detail}*")

                messages = [{"role": "system", "content": prompts.tutor_system()}]
                messages += [{"role": m["role"], "content": m["content"]} for m in history]
                messages.append({"role": "user", "content": question})
                answer, srcs, steps = agent.run_agent(messages, use_web=use_web,
                                                      use_materials=use_mat, on_step=on_step)
                status.update(label=f"Done · {len(steps)} tool step(s)", state="complete")
        except Exception as e:
            traceback.print_exc()
            answer, srcs = f"⚠️ Sorry, something went wrong: {e}", []

    st.session_state.chat.append({"role": "assistant", "content": answer, "sources": srcs})
    st.session_state.activity += 1
    st.rerun()


# ======================================================================
# PAGE: LESSONS
# ======================================================================
IDEAS = ["Present perfect vs past simple", "Conditionals (zero to third)", "Phrasal verbs with 'get'",
         "Linking words for essays", "Polite requests in business emails", "Articles: a, an, the"]


def page_lessons():
    hero("Smart Lessons", "Learn any topic",
            "Your tutor searches trusted online lessons or your own material, then teaches you step by step.")

    c1, c2 = st.columns([3, 2])
    topic = c1.text_input("Lesson topic", placeholder="e.g. Reported speech, IELTS Task 1 vocabulary…")
    has_mat = bool(st.session_state.materials)
    options = {"🌐 Online sources": "web"}
    if has_mat:
        options = {"🌐 Online sources": "web", "📄 My materials": "materials", "🔀 Both": "both"}
    source = c2.radio("Learn from", list(options), horizontal=True)
    pills(IDEAS)

    if st.button("🚀 Teach me", type="primary") and not need_key():
        if not topic.strip():
            st.warning("Please type a lesson topic first.")
            st.stop()
        mode = options[source]
        try:
            with st.status("Preparing your lesson…", expanded=True) as status:
                def on_step(label, detail):
                    status.update(label=f"{label}…")
                    st.write(f"{label}: *{detail}*")

                messages = [{"role": "system", "content": prompts.tutor_system()},
                            {"role": "user", "content": prompts.lesson_task(topic.strip(), mode)}]
                text, srcs, _ = agent.run_agent(messages, use_web=mode in ("web", "both"),
                                                use_materials=mode in ("materials", "both"),
                                                on_step=on_step)
                status.update(label="Lesson ready ✔", state="complete", expanded=False)
            st.session_state.lesson = {"topic": topic.strip(), "text": text, "sources": srcs}
            st.session_state.pop("lesson_quiz", None)
            memory.log_lesson(topic.strip())
        except Exception as e:
            traceback.print_exc()
            st.error(f"Could not build the lesson: {e}")

    lesson = st.session_state.get("lesson")
    if not lesson:
        return

    section(f"LESSON · {lesson['topic'].upper()}")
    st.markdown(lesson["text"])
    sources(lesson["sources"])
    speak_button(lesson["text"][:1200], key="lesson", label="🔊 Listen to the lesson start")

    section("CHECK YOUR UNDERSTANDING")
    if st.button("🧠 Make a quiz on this lesson"):
        with st.spinner("Creating quiz…"):
            try:
                data = llm.chat_json(prompts.quiz_messages(lesson["text"]))
                st.session_state.lesson_quiz = data.get("questions", [])
                st.session_state.quiz_round = st.session_state.get("quiz_round", 0) + 1
            except Exception as e:
                traceback.print_exc()
                st.error(f"Quiz failed: {e}")
    if st.session_state.get("lesson_quiz"):
        quiz(st.session_state.lesson_quiz, key=f"lesson_{st.session_state.quiz_round}")


# ======================================================================
# PAGE: WRITING
# ======================================================================
TASK_TYPES = ["Paragraph", "Formal email", "Informal letter", "Opinion essay",
              "IELTS Task 2 essay", "IELTS Task 1 report", "Story", "Product review"]


def page_writing():
    hero("Writing Coach", "Write better English",
            "Get a task, write your answer, and receive scores, corrections, vocabulary upgrades and an improved version.")

    c1, c2 = st.columns([2, 1])
    task_type = c1.selectbox("Task type", TASK_TYPES)
    c2.write("")
    if c2.button("🎲 Give me a task", width="stretch") and not need_key():
        with st.spinner("Creating a task…"):
            try:
                st.session_state.writing_task = llm.chat_json(prompts.writing_prompt_messages(task_type))
            except Exception as e:
                traceback.print_exc()
                st.error(f"Could not create a task: {e}")

    task = st.session_state.get("writing_task")
    task_text = ""
    if task:
        task_text = task.get("task", "")
        st.markdown(f"<div class='card'><div class='icon'>📝</div><h4>{esc(task.get('title'))}</h4>"
                    f"<p>{esc(task_text)}</p><p style='margin-top:8px'>Length: "
                    f"{esc(task.get('word_limit'))}</p></div>", unsafe_allow_html=True)
        pills(task.get("tips", []))

    text = st.text_area("Your writing", height=260, key="writing_text",
                        placeholder="Write here… (or paste your own text for checking)")
    words = len(text.split())
    st.caption(f"{words} words")

    if st.button("✨ Check my writing", type="primary") and not need_key():
        if words < 5:
            st.warning("Please write at least a few sentences first.")
            st.stop()
        with st.spinner("Your tutor is reading carefully…"):
            try:
                fb = llm.chat_json(prompts.writing_feedback_messages(task_type, task_text, text))
                st.session_state.writing_feedback = fb
                memory.log_score("Writing", fb.get("overall", 0))
                memory.log_mistakes(fb.get("corrections"))
            except Exception as e:
                traceback.print_exc()
                st.error(f"Feedback failed: {e}")

    fb = st.session_state.get("writing_feedback")
    if not fb:
        return

    section("YOUR RESULTS")
    c1, c2 = st.columns([1, 3])
    with c1:
        score_ring(fb.get("overall"), f"Level ≈ {fb.get('cefr_estimate', '?')}")
    with c2:
        st.markdown(fb.get("summary", ""))
        subscores(fb.get("scores", {}))

    t1, t2, t3, t4 = st.tabs(["🛠️ Corrections", "📚 Vocabulary", "✅ Improved version", "💪 Strengths"])
    with t1:
        corrections(fb.get("corrections")) if fb.get("corrections") else st.success("No major mistakes found!")
    with t2:
        for v in fb.get("vocabulary_upgrades", []):
            st.markdown(f"**{v.get('word')}** → **{v.get('better')}**  \n*{v.get('example')}*")
    with t3:
        st.markdown(fb.get("improved_version", ""))
        speak_button(fb.get("improved_version", "")[:1200], key="writing_improved")
    with t4:
        for s in fb.get("strengths", []):
            st.markdown(f"- {s}")
    if fb.get("next_step"):
        st.info(f"🎯 **Next step:** {fb['next_step']}")


# ======================================================================
# PAGE: SPEAKING
# ======================================================================
def page_speaking():
    hero("Speaking Coach", "Speak with confidence",
            "Answer a question out loud. Your tutor transcribes it, scores fluency, grammar and vocabulary, "
            "and shows a model answer you can listen to.")

    c1, c2 = st.columns([3, 1])
    custom = c1.text_input("Your own question or topic (optional)",
                           placeholder="e.g. Describe your hometown")
    c2.write("")
    if c2.button("🎲 New question", width="stretch") and not need_key():
        with st.spinner("Choosing a question…"):
            try:
                st.session_state.speak_q = llm.chat_json(prompts.speaking_question_messages())
                st.session_state.pop("speak_fb", None)
                st.session_state.pop("_audio_speak_q", None)
            except Exception as e:
                traceback.print_exc()
                st.error(f"Could not create a question: {e}")

    q = st.session_state.get("speak_q")
    question = custom.strip() or (q.get("question") if q else "")
    if not question:
        st.info("Click **New question** or type your own topic to begin.")
        return

    st.markdown(f"<div class='card'><div class='icon'>🎤</div><h4>Your question</h4>"
                f"<p style='color:#e6f1ff;font-size:1.05rem'>{esc(question)}</p></div>",
                unsafe_allow_html=True)
    if q and not custom.strip():
        pills(q.get("hints", []))
        st.caption(f"Try to speak for about {q.get('target_seconds', 60)} seconds.")
    speak_button(question, key="speak_q", label="🔊 Hear the question")

    section("RECORD YOUR ANSWER")
    rec = st.audio_input("Press the mic, speak, then press stop")
    with st.expander("No microphone? Upload an audio file instead"):
        up = st.file_uploader("Audio file", type=["wav", "mp3", "m4a", "ogg", "webm"])
    clip = rec or up

    if clip and st.button("🧠 Analyse my speaking", type="primary") and not need_key():
        try:
            with st.spinner("Listening to your answer…"):
                result = audio.transcribe(clip.getvalue(), clip.name or "speech.wav")
            transcript = result["text"]
            if len(transcript.split()) < 3:
                st.warning("I could not hear enough words. Please record again a bit louder.")
                return
            wpm = round(len(transcript.split()) / (result["duration"] / 60)) if result.get("duration") else None
            with st.spinner("Scoring your answer…"):
                fb = llm.chat_json(prompts.speaking_feedback_messages(question, transcript, wpm))
            fb["transcript"], fb["wpm"] = transcript, wpm
            st.session_state.speak_fb = fb
            st.session_state.pop("_audio_speak_model", None)
            memory.log_score("Speaking", fb.get("overall", 0))
            memory.log_mistakes(fb.get("corrections"))
        except Exception as e:
            traceback.print_exc()
            st.error(f"Analysis failed: {e}")

    fb = st.session_state.get("speak_fb")
    if not fb:
        return

    section("YOUR RESULTS")
    c1, c2 = st.columns([1, 3])
    with c1:
        score_ring(fb.get("overall"), f"{fb.get('wpm') or '—'} words/min")
    with c2:
        st.markdown(fb.get("summary", ""))
        subscores(fb.get("scores", {}))

    t1, t2, t3, t4 = st.tabs(["📝 What you said", "🛠️ Corrections", "🗣️ Pronunciation & phrases", "⭐ Model answer"])
    with t1:
        st.markdown(f"> {fb.get('transcript', '')}")
        st.caption("Natural speed for conversation is about 110-150 words per minute.")
    with t2:
        corrections(fb.get("corrections")) if fb.get("corrections") else st.success("Great grammar!")
        for s in fb.get("strengths", []):
            st.markdown(f"- 💪 {s}")
    with t3:
        for tip in fb.get("pronunciation_tips", []):
            st.markdown(f"- {tip}")
        pills(fb.get("useful_phrases", []))
    with t4:
        st.markdown(fb.get("model_answer", ""))
        speak_button(fb.get("model_answer", ""), key="speak_model", label="🔊 Listen to the model answer")


# ======================================================================
# PAGE: LISTENING
# ======================================================================
KINDS = ["short dialogue between two people", "short talk / announcement",
         "news-style report", "story", "lecture extract"]
TOPICS = ["At the airport", "Job interview", "Climate change", "Ordering food",
          "Healthy habits", "Technology at work"]


def page_listening():
    hero("Listening Lab", "Train your ears",
            "Listen to a natural passage at your level, answer the questions, then check the transcript.")

    c1, c2 = st.columns(2)
    topic = c1.text_input("Topic", value="", placeholder="e.g. " + TOPICS[0])
    kind = c2.selectbox("Type", KINDS)
    pills(TOPICS)

    if st.button("🎧 Create listening exercise", type="primary") and not need_key():
        try:
            with st.spinner("Writing the script…"):
                data = llm.chat_json(prompts.listening_messages(topic.strip() or TOPICS[0], kind))
            with st.spinner("Recording the audio…"):
                data["audio"] = audio.text_to_speech(data.get("script", ""), st.session_state.voice)
            st.session_state.listening = data
            st.session_state.listen_round = st.session_state.get("listen_round", 0) + 1
        except Exception as e:
            traceback.print_exc()
            st.error(f"Could not create the exercise: {e}")

    ex = st.session_state.get("listening")
    if not ex:
        return

    section(ex.get("title", "LISTENING").upper())
    audio_bytes, mime = ex["audio"]
    st.audio(audio_bytes, format=mime)
    st.caption("Tip: listen twice before answering. Don't open the transcript yet!")

    quiz(ex.get("questions", []), key=f"listen_{st.session_state.listen_round}", skill="Listening")

    with st.expander("📜 Show transcript"):
        st.markdown(ex.get("script", ""))
    if ex.get("vocabulary"):
        with st.expander("📚 Key vocabulary"):
            for v in ex["vocabulary"]:
                st.markdown(f"**{v.get('word')}** — {v.get('meaning')}")


# ======================================================================
# PAGE: LIBRARY
# ======================================================================
def page_library():
    hero("My Materials", "Teach from your notes",
            "Upload PDFs, Word files or text notes. The tutor uses them in Chat and Lessons. "
            "Files stay only in this session and are not stored on the server.")

    files = st.file_uploader("Upload study material", type=["pdf", "docx", "txt", "md"],
                             accept_multiple_files=True)
    if files and st.button("📥 Add to my library", type="primary"):
        for f in files:
            try:
                n = materials.add_material(f)
                if n:
                    st.success(f"Added **{f.name}** ({n} sections)")
                else:
                    st.warning(f"No readable text in {f.name} (scanned PDF?)")
            except Exception as e:
                traceback.print_exc()
                st.error(f"Could not read {f.name}: {e}")

    section("LIBRARY")
    mats = st.session_state.materials
    if not mats:
        st.info("No materials yet. Upload a file above, then ask Nova about it in the Tutor or Lessons page.")
        return
    for i, m in enumerate(mats):
        with st.expander(f"📄 {m['name']} · {len(m['chunks'])} sections · {m['chars']:,} characters"):
            st.caption(m["preview"] + "…")
            if st.button("🗑️ Remove", key=f"rm_{i}"):
                st.session_state.materials.pop(i)
                st.rerun()


# ======================================================================
# MAIN: SIDEBAR + NAVIGATION
# ======================================================================



inject_css()
memory.memory_init()

PAGES = {
    "home": st.Page(page_home, title="Home", icon="🏠", url_path="home", default=True),
    "tutor": st.Page(page_tutor, title="AI Tutor", icon="💬", url_path="tutor"),
    "lessons": st.Page(page_lessons, title="Lessons", icon="📘", url_path="lessons"),
    "writing": st.Page(page_writing, title="Writing", icon="✍️", url_path="writing"),
    "speaking": st.Page(page_speaking, title="Speaking", icon="🎙️", url_path="speaking"),
    "listening": st.Page(page_listening, title="Listening", icon="🎧", url_path="listening"),
    "materials": st.Page(page_library, title="My Materials", icon="📂", url_path="materials"),
}
current_page = st.navigation(list(PAGES.values()), position="hidden")   # menu is drawn in the app bar


def app_bar():
    """Mobile-app style top bar: brand + Menu, Settings and Memory buttons (no sidebar needed)."""
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key="appbar"):
        st.markdown(f"<div class='brand'>⚡ {APP_NAME}</div>", unsafe_allow_html=True)

        with st.popover("☰", help="Menu"):
            for page in PAGES.values():
                st.page_link(page, width="stretch")

        with st.popover("⚙️", help="Settings"):
            st.markdown("**Learning settings**")
            if not get_api_key():
                st.text_input("Groq API key", type="password", key="user_api_key",
                              help="Add GROQ_API_KEY in Streamlit secrets to hide this box.")
            st.selectbox("Your level", LEVELS, key="level")
            st.selectbox("Your goal", GOALS, key="goal")
            st.toggle("Explain in Urdu too", key="explain_urdu")
            labels = list(CHAT_MODELS)
            current = [k for k, v in CHAT_MODELS.items() if v == st.session_state.model]
            choice = st.selectbox("AI model", labels, index=labels.index(current[0]) if current else 0)
            st.session_state.model = CHAT_MODELS[choice]
            st.selectbox("Tutor voice", TTS_VOICES, key="voice")
            with st.expander("🩺 System check"):
                if st.button("Run check", width="stretch"):
                    run_system_check()

        with st.popover("🧠", help="Session memory"):
            st.markdown("**🧠 Session memory**")
            st.markdown(f"<div class='memory'>{html.escape(memory.memory_summary()).replace(chr(10), '<br>')}</div>",
                        unsafe_allow_html=True)
            st.caption("Memory lasts until you close or refresh the app.")
            if st.button("♻️ Start a new session", width="stretch"):
                memory.memory_reset()
                for k in list(st.session_state):
                    if k.startswith(("_audio_", "_quiz_", "lesson", "writing_", "speak_", "listen")):
                        del st.session_state[k]
                st.rerun()


app_bar()
current_page.run()
