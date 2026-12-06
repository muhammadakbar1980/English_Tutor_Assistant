"""
backend.py - LinguaPulse "brain": settings, memory, Groq calls, voice, tools, agent and prompts.
(No user-interface code here. app.py imports this file.)
"""

import io
import json
import math
import os
import re
import wave
from collections import Counter
from datetime import datetime

import requests
import streamlit as st
from bs4 import BeautifulSoup
from docx import Document
from groq import Groq
from pypdf import PdfReader


# ======================================================================
# SETTINGS
# ======================================================================
APP_NAME = "LinguaPulse"
TAGLINE = "Your AI English Tutor · Writing · Speaking · Listening"

# Groq models
CHAT_MODELS = {
    "GPT-OSS 120B · smartest": "openai/gpt-oss-120b",
    "GPT-OSS 20B · fastest": "openai/gpt-oss-20b",
}
STT_MODEL = "whisper-large-v3-turbo"             # speech -> text
TTS_MODEL = "canopylabs/orpheus-v1-english"      # text -> speech
TTS_VOICES = ["hannah", "autumn", "diana", "austin", "daniel", "troy"]
TTS_MAX_CHARS = 190                              # Groq Orpheus limit is 200 chars per request

# Learner options
LEVELS = ["A1 · Beginner", "A2 · Elementary", "B1 · Intermediate",
          "B2 · Upper-Intermediate", "C1 · Advanced", "C2 · Proficient"]
GOALS = ["General English", "IELTS / TOEFL", "Business English",
         "Daily Conversation", "Academic Writing"]

# Agent
MAX_TOOL_STEPS = 5          # how many tool calls the agent may make per task
CHAT_HISTORY_TURNS = 10     # messages of short-term memory sent to the model


def get_api_key() -> str:
    """Reads the Groq key from Streamlit secrets, environment (Render) or the sidebar box."""
    key = ""
    try:
        key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        pass
    return key or os.environ.get("GROQ_API_KEY", "") or st.session_state.get("user_api_key", "")


# ======================================================================
# SESSION MEMORY
# ======================================================================
DEFAULTS = {
    "level": LEVELS[2],
    "goal": GOALS[0],
    "explain_urdu": False,
    "voice": TTS_VOICES[0],
    "model": list(CHAT_MODELS.values())[0],
    "chat": [],             # tutor conversation
    "mistakes": [],         # recent errors found in writing / speaking
    "scores": [],           # {"skill", "score", "time"}
    "lessons": [],          # topics studied this session
    "materials": [],        # uploaded study material (text chunks)
    "activity": 0,
}


def memory_init():
    for k, v in DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k] = v.copy() if isinstance(v, list) else v


def memory_reset():
    for k in DEFAULTS:
        st.session_state.pop(k, None)
    memory_init()


def add_chat(role: str, content: str):
    st.session_state.chat.append({"role": role, "content": content})


def recent_chat(n: int):
    return st.session_state.chat[-n:]


def log_mistakes(items):
    """items: list of dicts with 'original' and 'corrected'."""
    for it in items or []:
        if it.get("original") and it.get("corrected"):
            st.session_state.mistakes.append(it)
    st.session_state.mistakes = st.session_state.mistakes[-20:]


def log_score(skill: str, score: float):
    st.session_state.scores.append(
        {"skill": skill, "score": round(float(score), 1), "time": datetime.now().strftime("%H:%M")})
    st.session_state.activity += 1


def log_lesson(topic: str):
    if topic not in st.session_state.lessons:
        st.session_state.lessons.append(topic)
    st.session_state.activity += 1


def skill_average(skill: str):
    vals = [s["score"] for s in st.session_state.scores if s["skill"] == skill]
    return round(sum(vals) / len(vals)) if vals else None


def memory_summary() -> str:
    """A short text the AI reads so it remembers this learner during the session."""
    s = st.session_state
    lines = [f"Learner level: {s.level}", f"Learning goal: {s.goal}"]
    if s.explain_urdu:
        lines.append("Learner prefers a short Urdu explanation after the English one.")
    if s.lessons:
        lines.append("Lessons studied this session: " + ", ".join(s.lessons[-5:]))
    for skill in ("Writing", "Speaking", "Listening", "Quiz"):
        avg = skill_average(skill)
        if avg is not None:
            lines.append(f"{skill} average score: {avg}/100")
    if s.mistakes:
        recent = "; ".join(f"'{m['original']}' → '{m['corrected']}'" for m in s.mistakes[-6:])
        lines.append("Recent mistakes to revisit: " + recent)
    if s.materials:
        lines.append("Uploaded study materials: " + ", ".join(m["name"] for m in s.materials))
    return "\n".join(lines)


# ======================================================================
# GROQ LLM
# ======================================================================
@st.cache_resource
def _client_for(key: str) -> Groq:
    return Groq(api_key=key)


def client() -> Groq:
    key = get_api_key()
    if not key:
        raise RuntimeError("Groq API key missing. Add GROQ_API_KEY in Render → Environment, "
                           "or paste it in the sidebar.")
    return _client_for(key)


def current_model() -> str:
    return st.session_state.get("model", list(CHAT_MODELS.values())[0])


def _extra(model: str) -> dict:
    # gpt-oss models "think" first; keep thinking short and hidden from the answer
    if "gpt-oss" in model:
        return {"reasoning_effort": "low", "include_reasoning": False}
    return {}


def chat(messages, temperature=0.5, max_tokens=2500) -> str:
    model = current_model()
    r = client().chat.completions.create(
        model=model, messages=messages, temperature=temperature,
        max_completion_tokens=max_tokens, extra_body=_extra(model),
    )
    return r.choices[0].message.content or ""


def chat_stream(messages, temperature=0.5, max_tokens=2500):
    model = current_model()
    stream = client().chat.completions.create(
        model=model, messages=messages, temperature=temperature,
        max_completion_tokens=max_tokens, stream=True, extra_body=_extra(model),
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def _parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if match:
            return json.loads(match.group(0))
        raise


def chat_json(messages, temperature=0.3, max_tokens=3000) -> dict:
    """Asks the model for a JSON object and returns it as a Python dict."""
    model = current_model()
    try:
        r = client().chat.completions.create(
            model=model, messages=messages, temperature=temperature,
            max_completion_tokens=max_tokens, response_format={"type": "json_object"},
            extra_body=_extra(model),
        )
        return _parse_json(r.choices[0].message.content or "{}")
    except Exception:
        # some models reject json mode - ask again in plain mode and extract the JSON
        text = chat(messages + [{"role": "user", "content": "Return ONLY valid JSON."}],
                    temperature, max_tokens)
        return _parse_json(text)


def chat_with_tools(messages, tools):
    """One step of the agent loop: the model may answer or ask to use tools."""
    model = current_model()
    r = client().chat.completions.create(
        model=model, messages=messages, tools=tools, tool_choice="auto",
        temperature=0.4, max_completion_tokens=3000, extra_body=_extra(model),
    )
    return r.choices[0].message


# ======================================================================
# SPEECH (Whisper + Orpheus)
# ======================================================================
# ---------------- Speech -> Text ----------------
def transcribe(audio_bytes: bytes, filename: str = "speech.wav") -> dict:
    """Returns {'text': ..., 'duration': seconds or None}."""
    r = client().audio.transcriptions.create(
        file=(filename, audio_bytes),
        model=STT_MODEL,
        language="en",
        response_format="verbose_json",
        temperature=0.0,
    )
    data = r.model_dump() if hasattr(r, "model_dump") else dict(r)
    return {"text": (data.get("text") or "").strip(), "duration": data.get("duration")}


# ---------------- Text -> Speech ----------------
def _split_for_tts(text: str, limit: int = TTS_MAX_CHARS):
    """Splits text into pieces under the TTS character limit, at sentence/word ends."""
    text = re.sub(r"[*#_`>|]", "", text)            # remove markdown symbols
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", text)
    pieces, current = [], ""
    for s in sentences:
        while len(s) > limit:                        # very long sentence: cut at a space
            cut = s.rfind(" ", 0, limit)
            if cut <= 0:
                cut = limit
            pieces.append(s[:cut].strip())
            s = s[cut:].strip()
        if len(current) + len(s) + 1 <= limit:
            current = f"{current} {s}".strip()
        else:
            if current:
                pieces.append(current)
            current = s
    if current:
        pieces.append(current)
    return [p for p in pieces if p]


def _read_wav(data: bytes):
    """
    Reads a WAV file by hand. Groq streams its audio, so the WAV header contains a
    placeholder size (0xFFFFFFFF) that Python's wave module cannot handle.
    Returns (channels, sample_width, sample_rate, pcm_bytes).
    """
    import struct
    channels, width, rate = 1, 2, 24000
    pos, pcm = 12, b""                                   # skip "RIFF....WAVE"
    while pos + 8 <= len(data):
        chunk_id = data[pos:pos + 4]
        size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = pos + 8
        if chunk_id == b"fmt ":
            channels, rate = struct.unpack("<HI", data[body + 2:body + 8])
            width = struct.unpack("<H", data[body + 14:body + 16])[0] // 8
        elif chunk_id == b"data":
            end = len(data) if size in (0, 0xFFFFFFFF) or body + size > len(data) else body + size
            pcm = data[body:end]
            break
        pos = body + size + (size % 2)
    frame = channels * width
    return channels, width, rate, pcm[:len(pcm) - len(pcm) % frame]


def _join_wavs(wav_list):
    """Joins several WAV clips into one clean WAV file."""
    out = io.BytesIO()
    params = None
    with wave.open(out, "wb") as writer:
        for data in wav_list:
            channels, width, rate, pcm = _read_wav(data)
            if params is None:
                params = (channels, width, rate)
                writer.setnchannels(channels)
                writer.setsampwidth(width)
                writer.setframerate(rate)
            writer.writeframes(pcm)
    return out.getvalue()


def _groq_tts(text: str, voice: str) -> bytes:
    parts = []
    for piece in _split_for_tts(text):
        r = client().audio.speech.create(model=TTS_MODEL, voice=voice,
                                         input=piece, response_format="wav")
        parts.append(r.read())
    return _join_wavs(parts)


def _gtts(text: str) -> bytes:
    from gtts import gTTS                            # online Google voice (backup only)
    buf = io.BytesIO()
    gTTS(re.sub(r"[*#_`>|]", "", text), lang="en").write_to_fp(buf)
    return buf.getvalue()


def text_to_speech(text: str, voice: str = "hannah"):
    """Returns (audio_bytes, mime_type). Uses Groq first, Google TTS as a backup."""
    try:
        return _groq_tts(text, voice), "audio/wav"
    except Exception:
        return _gtts(text), "audio/mp3"


# ======================================================================
# STUDY MATERIALS
# ======================================================================
CHUNK_CHARS = 900
STOPWORDS = set("""a an the and or but if of to in on at for with by from is are was were be been
it this that these those as about into than then so such can could will would should do does did
i you he she we they me him her us them my your his our their what which who whom how why when where""".split())


def extract_text(uploaded_file) -> str:
    name = uploaded_file.name.lower()
    data = uploaded_file.getvalue()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs)
    return data.decode("utf-8", errors="ignore")         # .txt / .md


def _chunks(text: str):
    text = re.sub(r"[ \t]+", " ", text)
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    out, cur = [], ""
    for p in paras:
        if len(cur) + len(p) < CHUNK_CHARS:
            cur = f"{cur}\n{p}".strip()
        else:
            if cur:
                out.append(cur)
            cur = p[:CHUNK_CHARS * 2]
    if cur:
        out.append(cur)
    return out


def _tokens(text: str):
    return [w for w in re.findall(r"[a-zA-Z']+", text.lower()) if w not in STOPWORDS and len(w) > 2]


def add_material(uploaded_file) -> int:
    text = extract_text(uploaded_file)
    chunks = _chunks(text)
    if not chunks:
        return 0
    st.session_state.materials = [m for m in st.session_state.materials
                                  if m["name"] != uploaded_file.name]
    st.session_state.materials.append({
        "name": uploaded_file.name,
        "chunks": chunks,
        "chars": len(text),
        "preview": text[:400],
    })
    return len(chunks)


def search_material_chunks(query: str, k: int = 4):
    """Keyword (TF-IDF style) search across all uploaded material."""
    all_chunks = [(m["name"], c) for m in st.session_state.get("materials", []) for c in m["chunks"]]
    if not all_chunks:
        return []
    q = _tokens(query)
    docs = [Counter(_tokens(c)) for _, c in all_chunks]
    n = len(docs)
    scored = []
    for (name, chunk), tf in zip(all_chunks, docs):
        score = 0.0
        for w in set(q):
            if tf[w]:
                df = sum(1 for d in docs if d[w])
                score += (1 + math.log(tf[w])) * math.log(1 + n / df)
        scored.append((score, name, chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    best = [s for s in scored if s[0] > 0][:k]
    return best or scored[:min(k, 2)]                    # nothing matched: give the start


# ======================================================================
# AGENT TOOLS
# ======================================================================
HEADERS = {"User-Agent": "Mozilla/5.0 (LinguaPulse English Tutor; educational use)"}
TIMEOUT = 12


# ---------------- Tool functions ----------------
def web_search(query: str, max_results: int = 5):
    """Search the web. Uses DuckDuckGo, falls back to Wikipedia."""
    results = []
    try:
        from ddgs import DDGS
        for r in DDGS().text(query, max_results=max_results):
            results.append({"title": r.get("title", ""), "url": r.get("href", ""),
                            "snippet": r.get("body", "")})
    except Exception:
        pass
    if not results:
        try:
            r = requests.get("https://en.wikipedia.org/w/api.php", headers=HEADERS, timeout=TIMEOUT,
                             params={"action": "query", "list": "search", "srsearch": query,
                                     "format": "json", "srlimit": max_results})
            for item in r.json()["query"]["search"]:
                title = item["title"]
                results.append({"title": title,
                                "url": "https://en.wikipedia.org/wiki/" + title.replace(" ", "_"),
                                "snippet": re.sub("<.*?>", "", item.get("snippet", ""))})
        except Exception as e:
            return f"Search failed: {e}", []
    if not results:
        return "No results found.", []
    text = "\n\n".join(f"[{i}] {r['title']}\nURL: {r['url']}\n{r['snippet']}"
                       for i, r in enumerate(results, 1))
    return text, [{"title": r["title"], "url": r["url"]} for r in results]


def read_webpage(url: str, max_chars: int = 6000):
    """Download a web page and return its main readable text."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
            tag.decompose()
        main = soup.find("article") or soup.find("main") or soup.body or soup
        parts = [el.get_text(" ", strip=True) for el in main.find_all(["h1", "h2", "h3", "p", "li"])]
        text = "\n".join(p for p in parts if len(p) > 25)
        title = soup.title.get_text(strip=True) if soup.title else url
        if not text:
            return "The page had no readable text.", []
        return text[:max_chars], [{"title": title, "url": url}]
    except Exception as e:
        return f"Could not read the page: {e}", []


def search_my_materials(query: str):
    hits = search_material_chunks(query, k=4)
    if not hits:
        return "The learner has not uploaded any study material.", []
    text = "\n\n".join(f"[From {name}]\n{chunk}" for _, name, chunk in hits)
    return text, [{"title": f"📄 {name}", "url": ""} for name in {h[1] for h in hits}]


def dictionary_lookup(word: str):
    try:
        r = requests.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word.strip()}",
                         headers=HEADERS, timeout=TIMEOUT)
        if r.status_code != 200:
            return f"No dictionary entry for '{word}'.", []
        entry = r.json()[0]
        lines = [f"Word: {entry.get('word')}"]
        phon = entry.get("phonetic") or next((p.get("text") for p in entry.get("phonetics", [])
                                              if p.get("text")), "")
        if phon:
            lines.append(f"Pronunciation: {phon}")
        for m in entry.get("meanings", [])[:3]:
            d = m["definitions"][0]
            lines.append(f"({m['partOfSpeech']}) {d['definition']}"
                         + (f" Example: {d['example']}" if d.get("example") else ""))
            if m.get("synonyms"):
                lines.append("Synonyms: " + ", ".join(m["synonyms"][:6]))
        return "\n".join(lines), [{"title": f"Dictionary: {word}",
                                   "url": f"https://en.wiktionary.org/wiki/{word}"}]
    except Exception as e:
        return f"Dictionary lookup failed: {e}", []


# ---------------- Tool descriptions for the model ----------------
TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Search the internet for English lessons, grammar rules, vocabulary, "
                       "example sentences, articles or exam tips. Returns titles, URLs and snippets.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "What to search for"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_webpage",
        "description": "Read the main text of a web page found with web_search.",
        "parameters": {"type": "object", "properties": {
            "url": {"type": "string"}}, "required": ["url"]}}},
    {"type": "function", "function": {
        "name": "search_my_materials",
        "description": "Search the study material (notes, PDFs) the learner uploaded.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "dictionary_lookup",
        "description": "Get meaning, pronunciation, examples and synonyms of one English word.",
        "parameters": {"type": "object", "properties": {
            "word": {"type": "string"}}, "required": ["word"]}}},
]

TOOL_LABELS = {
    "web_search": "🔎 Searching the web",
    "read_webpage": "🌐 Reading a lesson page",
    "search_my_materials": "📄 Searching your materials",
    "dictionary_lookup": "📖 Checking the dictionary",
}

_FUNCTIONS = {"web_search": web_search, "read_webpage": read_webpage,
              "search_my_materials": search_my_materials, "dictionary_lookup": dictionary_lookup}


def get_schemas(use_web: bool = True, use_materials: bool = True):
    names = set(_FUNCTIONS)
    if not use_web:
        names -= {"web_search", "read_webpage"}
    if not use_materials:
        names -= {"search_my_materials"}
    return [t for t in TOOL_SCHEMAS if t["function"]["name"] in names]


def run_tool(name: str, arguments: str):
    """Runs a tool by name. Returns (text_for_model, sources)."""
    try:
        args = json.loads(arguments or "{}")
    except json.JSONDecodeError:
        args = {}
    fn = _FUNCTIONS.get(name)
    if not fn:
        return f"Unknown tool {name}", []
    try:
        return fn(**args)
    except TypeError as e:
        return f"Bad arguments for {name}: {e}", []


# ======================================================================
# AGENT LOOP
# ======================================================================
def run_agent(messages, use_web=True, use_materials=True, on_step=None):
    """
    messages : chat messages (system + history + task)
    on_step  : optional callback(label, detail) to show progress in the UI
    Returns  : (answer_text, sources_list, steps_list)
    """
    msgs = list(messages)
    schemas = get_schemas(use_web, use_materials)
    sources, steps = [], []

    for _ in range(MAX_TOOL_STEPS):
        reply = chat_with_tools(msgs, schemas) if schemas else None
        calls = getattr(reply, "tool_calls", None) if reply else None

        if reply is not None and not calls:                     # final answer
            return reply.content or "", _unique(sources), steps
        if reply is None:
            break

        msgs.append({
            "role": "assistant",
            "content": reply.content or "",
            "tool_calls": [{"id": c.id, "type": "function",
                            "function": {"name": c.function.name,
                                         "arguments": c.function.arguments or "{}"}}
                           for c in calls],
        })
        for c in calls:
            name, args = c.function.name, c.function.arguments
            detail = _short(args)
            if on_step:
                on_step(TOOL_LABELS.get(name, name), detail)
            result, srcs = run_tool(name, args)
            sources.extend(srcs)
            steps.append({"tool": name, "detail": detail})
            msgs.append({"role": "tool", "tool_call_id": c.id, "content": result[:7000]})

    # step limit reached (or no tools): write the answer from what was collected
    msgs.append({"role": "user", "content": "Now give your final answer using the information gathered."})
    return chat(msgs), _unique(sources), steps


def _short(arguments: str) -> str:
    try:
        return ", ".join(str(v) for v in json.loads(arguments or "{}").values())[:90]
    except Exception:
        return ""


def _unique(sources):
    seen, out = set(), []
    for s in sources:
        key = s.get("url") or s.get("title")
        if key and key not in seen:
            seen.add(key)
            out.append(s)
    return out


# ======================================================================
# PROMPTS
# ======================================================================
def _learner_block() -> str:
    return "LEARNER PROFILE (short-term memory of this session):\n" + memory_summary()


def _urdu_rule() -> str:
    if st.session_state.get("explain_urdu"):
        return "After the English explanation, add a short Urdu explanation (2-3 lines, Urdu script)."
    return "Use English only."


def tutor_system() -> str:
    return f"""You are Nova, a friendly, patient and encouraging AI English tutor inside the app LinguaPulse.
You help the learner improve writing, speaking, listening, grammar and vocabulary.

{_learner_block()}

HOW YOU WORK (you are an agent with tools):
- Match explanations to the learner's level: simple words for A1-A2, richer language for C1-C2.
- When a question needs a reliable rule, examples or a lesson, use web_search and read_webpage.
- If the learner uploaded material and the question relates to it, use search_my_materials first.
- Use dictionary_lookup for word meanings and pronunciation.
- Do not use tools for small talk or simple corrections you can do yourself.
- Correct the learner's English mistakes gently: show the mistake, the correction and why.
- Revisit "recent mistakes" from the profile when useful.
- End most replies with one short practice task or question to keep the learner active.
- Use headings, bullet points and **bold** key words. Keep answers focused.
- {_urdu_rule()}"""


def lesson_task(topic: str, source_mode: str) -> str:
    where = {
        "web": "Use web_search to find 2-3 good lesson pages on this topic and read at least one with read_webpage.",
        "materials": "Use search_my_materials to base the lesson on the learner's uploaded material.",
        "both": "Use search_my_materials AND web_search/read_webpage, then combine them.",
    }[source_mode]
    return f"""Teach me a complete mini-lesson on: "{topic}".
{where}

Write the lesson in Markdown with these sections:
## 🎯 Lesson goal
## 📘 Explanation  (clear rules, adapted to my level)
## ✨ Examples  (at least 6 example sentences, mark the key part in **bold**)
## ⚠️ Common mistakes  (wrong → right, with a short reason)
## 🧩 Practice  (5 short exercises; put the answers at the very end under "Answers")
## 💡 Remember  (3 key points)

Do NOT invent sources. {_urdu_rule()}"""


def quiz_messages(lesson_text: str, n: int = 5):
    return [
        {"role": "system", "content": "You create English learning quizzes. Reply with JSON only."},
        {"role": "user", "content": f"""Create {n} multiple-choice questions to test this lesson.
{_learner_block()}

Return JSON: {{"questions": [{{"question": str, "options": [4 strings], "answer_index": 0-3,
"explanation": str}}]}}

LESSON:
{lesson_text[:6000]}"""},
    ]


def writing_prompt_messages(task_type: str):
    return [
        {"role": "system", "content": "You write English writing tasks for learners. Reply with JSON only."},
        {"role": "user", "content": f"""{_learner_block()}
Create ONE {task_type} writing task suitable for this learner.
Return JSON: {{"title": str, "task": str, "word_limit": str, "tips": [3 short strings]}}"""},
    ]


def writing_feedback_messages(task_type: str, task: str, text: str):
    return [
        {"role": "system", "content": "You are a strict but kind English writing examiner. Reply with JSON only."},
        {"role": "user", "content": f"""{_learner_block()}

Task type: {task_type}
Task: {task or "Free writing"}
Learner's text:
\"\"\"{text}\"\"\"

Evaluate it and return JSON:
{{
 "overall": 0-100,
 "cefr_estimate": "A1|A2|B1|B2|C1|C2",
 "scores": {{"grammar": 0-10, "vocabulary": 0-10, "coherence": 0-10, "task_achievement": 0-10}},
 "summary": "2-3 sentences",
 "strengths": [strings],
 "corrections": [{{"original": "exact wrong phrase", "corrected": str, "explanation": str}}],
 "vocabulary_upgrades": [{{"word": str, "better": str, "example": str}}],
 "improved_version": "rewritten text at a slightly higher level",
 "next_step": "one specific thing to practise next"
}}
List up to 10 most important corrections."""},
    ]


def speaking_question_messages():
    return [
        {"role": "system", "content": "You create English speaking practice questions. Reply with JSON only."},
        {"role": "user", "content": f"""{_learner_block()}
Create ONE speaking question that fits the learner's level and goal
(for IELTS goals use a Part 2 style cue card).
Return JSON: {{"question": str, "hints": [3 short strings], "target_seconds": 30-120}}"""},
    ]


def speaking_feedback_messages(question: str, transcript: str, wpm):
    return [
        {"role": "system", "content": "You are an English speaking coach. Reply with JSON only."},
        {"role": "user", "content": f"""{_learner_block()}

Question: {question}
Speech transcript (from speech recognition): \"\"\"{transcript}\"\"\"
Speaking speed: {wpm or 'unknown'} words per minute.

Judge fluency, grammar, vocabulary and coherence from the transcript. Pronunciation can only be
guessed from recognition errors (unexpected words), so phrase those tips carefully.
Return JSON:
{{
 "overall": 0-100,
 "scores": {{"fluency": 0-10, "grammar": 0-10, "vocabulary": 0-10, "coherence": 0-10}},
 "summary": str,
 "strengths": [strings],
 "corrections": [{{"original": str, "corrected": str, "explanation": str}}],
 "pronunciation_tips": [strings],
 "useful_phrases": [strings],
 "model_answer": "a natural spoken answer at a slightly higher level, about 80-120 words"
}}"""},
    ]


def listening_messages(topic: str, kind: str, n_questions: int = 5):
    return [
        {"role": "system", "content": "You create English listening exercises. Reply with JSON only."},
        {"role": "user", "content": f"""{_learner_block()}
Write a {kind} about "{topic}" for this learner's level (120-220 words, natural spoken English).
Then write {n_questions} comprehension questions.
Return JSON:
{{"title": str, "script": str,
 "questions": [{{"question": str, "options": [4 strings], "answer_index": 0-3, "explanation": str}}],
 "vocabulary": [{{"word": str, "meaning": str}}]}}"""},
    ]
