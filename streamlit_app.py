import streamlit as st
import json
import re
import urllib.request
import urllib.parse
import urllib.error
from datetime import date

# Page Setup
st.set_page_config(page_title="Mathematik-Zauberer", page_icon="🧙‍♂️", layout="centered")

st.title("🧙‍♂️ Dein Mathematik-Zauberer")
st.write("Stelle mir eine Frage zur Mathematik! Ich helfe dir mit Erklärungen, Formeln und passenden Medien-Tipps.")

# Maximale Anfragen pro Tag
MAX_DAILY_QUESTIONS = 12
today_str = str(date.today())

# Session State Initialisierung
if "messages" not in st.session_state:
    st.session_state.messages = []
if "level" not in st.session_state:
    st.session_state.level = "normal"
if "last_topic" not in st.session_state:
    st.session_state.last_topic = None
if "last_active_date" not in st.session_state:
    st.session_state.last_active_date = today_str
if "question_count" not in st.session_state:
    st.session_state.question_count = 0

# Zähler zurücksetzen, wenn ein neuer Tag beginnt
if st.session_state.last_active_date != today_str:
    st.session_state.last_active_date = today_str
    st.session_state.question_count = 0

remaining_questions = MAX_DAILY_QUESTIONS - st.session_state.question_count

# Hinweis-Box zu Limit & Umwelt
st.info(
    f"💡 **Wichtiger Hinweis vorab:**\n"
    f"- **Nutzung:** Du hast heute noch **{remaining_questions} von {MAX_DAILY_QUESTIONS} Fragen** übrig.\n"
    f"- **Aktuelles Niveau:** **{st.session_state.level}**\n"
    f"- **Umwelthinweis 🌱:** Jede KI-Anfrage verbraucht Rechenleistung und Strom. Gehe deshalb bewusst und sparsam mit deinen Anfragen um!"
)

# API Key aus den Secrets laden
api_key = st.secrets.get("OPENROUTER_API_KEY", None)

if not api_key:
    st.error("⚠️ Bitte OPENROUTER_API_KEY in den Streamlit Secrets hinterlegen!")
    st.stop()


def verify_youtube_url(url: str) -> bool:
    """Prüft per HTTP-Request, ob das YouTube-Video erreichbar und nicht gesperrt/gelöscht ist."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status != 200:
                return False
            html = resp.read().decode("utf-8", errors="ignore")
            unavailable_markers = [
                "Video unavailable",
                "Dieses Video ist nicht verfügbar",
                "This video isn't available anymore",
                "Video has been removed",
            ]
            return not any(marker in html for marker in unavailable_markers)
    except Exception:
        return False


def find_verified_youtube_videos(query: str, limit: int = 3) -> list[tuple[str, str]]:
    """Sucht auf YouTube nach Lernvideos und gibt nur geprüfte (Titel, URL)-Paare zurück."""
    search_query = f"{query} Mathematik einfach erklärt"
    encoded = urllib.parse.quote_plus(search_query)
    search_url = f"https://www.youtube.com/results?search_query={encoded}"

    req = urllib.request.Request(
        search_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
        }
    )

    candidates: list[tuple[str, str]] = []
    seen_ids: set[str] = set()

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

        # Video-IDs und optionale Titel aus den Suchergebnissen extrahieren
        for match in re.finditer(r'"videoId":"([a-zA-Z0-9_-]{11})"', html):
            vid = match.group(1)
            if vid in seen_ids:
                continue
            seen_ids.add(vid)

            # Versuchen, einen naheliegenden Titel zu finden
            window = html[match.end(): match.end() + 400]
            title_match = re.search(r'"runs":\[\{"text":"([^"]{3,90})"', window)
            if title_match:
                raw_title = title_match.group(1)
                try:
                    title = json.loads(f'"{raw_title}"')
                except Exception:
                    title = raw_title
            else:
                title = f"Lernvideo: {query}"

            candidates.append((title, f"https://www.youtube.com/watch?v={vid}"))
            if len(candidates) >= limit * 3:
                break
    except Exception:
        pass

    verified: list[tuple[str, str]] = []
    for title, url in candidates:
        if verify_youtube_url(url):
            verified.append((title, url))
        if len(verified) >= limit:
            break

    return verified


def build_system_prompt(level_name: str) -> str:
    p1 = "Du bist ein freundlicher, geduldiger und hilfsbereiter Mathematik-Zauberer für Schülerinnen und Schüler.\n\n"
    p2 = (
        "STRIKTE REGELN:\n"
        "1. Beantworte AUSSCHLIESSLICH Fragen zur Mathematik.\n"
        "2. ERZEUGE KEINE BILDER, BILD-LINKS ODER ASCII-ZEICHNUNGEN!\n"
        "3. ERFINDE NIEMALS EIGENE YOUTUBE-LINKS ODER VIDEO-URLS!\n"
        "4. FORMATIERUNG FÜR FORMELN:\n"
        "   - Nutze NIEMALS eckige Klammern wie \\[...\\] oder \\(...\\) für LaTeX!\n"
        "   - Nutze für Formeln im Text IMMER einfache Dollarzeichen: $a^2 + b^2 = c^2$\n"
        "   - Nutze für freistehende Formeln IMMER doppelte Dollarzeichen:\n"
        "     $$\\frac{\\overline{ZA}}{\\overline{ZA'}} = \\frac{\\overline{ZB}}{\\overline{ZB'}}$$\n\n"
    )
    p3 = (
        "5. ABSCHLUSS JEDER ANTWORT (HALTE DICH EXAKT AN DIESE STRUKTUR):\n\n"
        "[[YOUTUBE_SUCHE: Kurzes deutsches Mathe-Thema]]\n\n"
        "---\n"
        "### 📚 Nachschlagen auf Ki-Pedia.ch\n"
        "Die Seite Ki-Pedia.ch ist hervorragend zum Forschen und Nachschlagen für Schülerinnen und Schüler!\n"
        "🔗 [Zu Ki-Pedia.ch wechseln](https://ki-pedia.ch)\n\n"
        "👉 **Kopiere diesen Suchtext für Ki-Pedia.ch:**\n"
        "*(Fahre mit der Maus über das graue Feld und klicke oben rechts auf das kleine Klemmbrett-Symbol zum Kopieren!)* 👇\n"
        "```text\n"
        "[Passendes Thema]\n"
        "```\n\n"
    )
    p4 = f"Erklär-Niveau: {level_name}.\n"
    return p1 + p2 + p3 + p4


def attach_verified_youtube_section(reply_text: str, fallback_topic: str) -> str:
    """Ersetzt den Platzhalter [[YOUTUBE_SUCHE: ...]] durch 3 geprüfte YouTube-Video-Links."""
    match = re.search(r"\[\[YOUTUBE_SUCHE:\s*(.+?)\]\]", reply_text)
    topic = match.group(1).strip() if match else fallback_topic

    videos = find_verified_youtube_videos(topic, limit=3)

    if videos:
        lines = [
            "---\n### 🎬 Drei geprüfte YouTube-Lernvideos",
            "Hier sind drei existierende Lernvideos zum Thema:\n"
        ]
        for idx, (title, url) in enumerate(videos, start=1):
            lines.append(f"- 🎥 [Video {idx}: {title}]({url})")
        lines.append(
            "\n💡 *Hinweis:* Beachte bitte, dass der Zugriff auf YouTube auf deinen Schul- oder Elterngeräten möglicherweise eingeschränkt sein kann.\n"
        )
        yt_block = "\n".join(lines)
    else:
        encoded = urllib.parse.quote_plus(f"{topic} Mathematik einfach erklärt")
        yt_block = (
            "---\n### 🎬 YouTube-Suche zum Thema\n"
            f"🔗 [Passende Lernvideos auf YouTube suchen](https://www.youtube.com/results?search_query={encoded})\n\n"
            "💡 *Hinweis:* Beachte bitte, dass der Zugriff auf YouTube auf deinen Schul- oder Elterngeräten möglicherweise eingeschränkt sein kann.\n"
        )

    if match:
        return reply_text[:match.start()] + yt_block + reply_text[match.end():]
    return f"{yt_block}\n{reply_text}"


def ask_openrouter(messages_history, key, level_name):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://streamlit.io",
        "X-Title": "Mathematik-Zauberer"
    }

    system_prompt = build_system_prompt(level_name)
    payload_messages = [{"role": "system", "content": system_prompt}] + [
        {"role": m["role"], "content": m["content"]} for m in messages_history
    ]

    data = {
        "model": "openrouter/auto",
        "max_tokens": 1500,
        "messages": payload_messages
    }

    req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers)
    try:
        with urllib.request.urlopen(req) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            return True, res_data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        error_detail = e.read().decode('utf-8')
        return False, f"⚠️ Fehler bei der Verbindung (HTTP {e.code}): {error_detail}"
    except Exception as e:
        return False, f"⚠️ Fehler bei der Anfrage: {e}"


def run_explanation(prompt_text: str, level_name: str, topic_label: str):
    st.session_state.messages.append({"role": "user", "content": prompt_text})
    with st.spinner("Der Mathematik-Zauberer denkt nach und prüft Lernvideos..."):
        ok, bot_reply = ask_openrouter(st.session_state.messages, api_key, level_name)
        if ok:
            st.session_state.question_count += 1
            bot_reply = attach_verified_youtube_section(bot_reply, topic_label)
    st.session_state.messages.append({"role": "assistant", "content": bot_reply})
    st.rerun()


# Bisherige Nachrichten anzeigen
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Eingabefeld mit Zähler-Logik
if remaining_questions > 0:
    user_input = st.chat_input("Deine Mathe-Frage (z.B. 'Wie geht der Satz des Pythagoras?')...")
else:
    st.chat_input("⛔ Tageslimit von 12 Fragen erreicht. Morgen kannst du wieder neue Fragen stellen!", disabled=True)
    st.warning("⛔ Du hast deine 12 Fragen für heute aufgebraucht. Bitte versuche es morgen wieder!")
    user_input = None

if user_input:
    st.session_state.last_topic = user_input
    run_explanation(user_input, st.session_state.level, user_input)

# Feedback-Buttons mit automatischer Neu-Erklärung
st.divider()
st.write("**Wie war die Erklärung?**")
col1, col2 = st.columns(2)

with col1:
    if st.button("🔴 Zu schwer (Einfacher erklären)"):
        st.session_state.level = "einfach"
        if st.session_state.last_topic and (MAX_DAILY_QUESTIONS - st.session_state.question_count) > 0:
            run_explanation(
                f"Bitte erkläre das Thema '{st.session_state.last_topic}' noch einmal deutlich einfacher und anschaulicher mit einem einfachen Beispiel.",
                "einfach",
                st.session_state.last_topic
            )
        elif not st.session_state.last_topic:
            st.toast("Alles klar! Die nächste Erklärung wird einfacher.")
        else:
            st.warning("⛔ Tageslimit erreicht – Niveau auf 'einfach' gesetzt.")

with col2:
    if st.button("🟢 Zu einfach (Mehr Details)"):
        st.session_state.level = "schwer"
        if st.session_state.last_topic and (MAX_DAILY_QUESTIONS - st.session_state.question_count) > 0:
            run_explanation(
                f"Bitte erkläre das Thema '{st.session_state.last_topic}' ausführlicher und mit mehr Details, Herleitung oder anspruchsvolleren Beispielen.",
                "schwer",
                st.session_state.last_topic
            )
        elif not st.session_state.last_topic:
            st.toast("Super! Die nächste Erklärung wird detaillierter.")
        else:
            st.warning("⛔ Tageslimit erreicht – Niveau auf 'schwer' gesetzt.")
