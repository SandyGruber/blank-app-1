import streamlit as st
import json
import urllib.request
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


def build_system_prompt(level_name: str) -> str:
    p1 = "Du bist ein freundlicher, geduldiger und hilfsbereiter Mathematik-Zauberer für Schülerinnen und Schüler.\n\n"
    p2 = (
        "STRIKTE REGELN:\n"
        "1. Beantworte AUSSCHLIESSLICH Fragen zur Mathematik.\n"
        "2. ERZEUGE KEINE BILDER, BILD-LINKS ODER ASCII-ZEICHNUNGEN!\n"
        "3. FORMATIERUNG FÜR FORMELN:\n"
        "   - Nutze NIEMALS eckige Klammern wie \\[...\\] oder \\(...\\) für LaTeX!\n"
        "   - Nutze für Formeln im Text IMMER einfache Dollarzeichen: $a^2 + b^2 = c^2$\n"
        "   - Nutze für freistehende Formeln IMMER doppelte Dollarzeichen:\n"
        "     $$\\frac{\\overline{ZA}}{\\overline{ZA'}} = \\frac{\\overline{ZB}}{\\overline{ZB'}}$$\n\n"
    )
    p3 = (
        "4. ABSCHLUSS JEDER ANTWORT (HALTE DICH EXAKT AN DIESE STRUKTUR):\n\n"
        "---\n"
        "### 🎬 Drei passende YouTube-Lernvideos\n"
        "Hier findest du drei verschiedene Lernvideos zum Thema:\n"
        "- 🎥 [Lernvideo 1: Kurzer Titel zum Thema](https://www.youtube.com/watch?v=VIDEO_ID_1)\n"
        "- 🎥 [Lernvideo 2: Kurzer Titel zum Thema](https://www.youtube.com/watch?v=VIDEO_ID_2)\n"
        "- 🎥 [Lernvideo 3: Kurzer Titel zum Thema](https://www.youtube.com/watch?v=VIDEO_ID_3)\n\n"
        "💡 *Hinweis:* Beachte bitte, dass der Zugriff auf YouTube auf deinen Schul- oder Elterngeräten möglicherweise eingeschränkt sein kann.\n\n"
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


def run_explanation(prompt_text: str, level_name: str):
    st.session_state.messages.append({"role": "user", "content": prompt_text})
    with st.spinner("Der Mathematik-Zauberer denkt nach..."):
        ok, bot_reply = ask_openrouter(st.session_state.messages, api_key, level_name)
        if ok:
            st.session_state.question_count += 1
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
    run_explanation(user_input, st.session_state.level)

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
                "einfach"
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
                "schwer"
            )
        elif not st.session_state.last_topic:
            st.toast("Super! Die nächste Erklärung wird detaillierter.")
        else:
            st.warning("⛔ Tageslimit erreicht – Niveau auf 'schwer' gesetzt.")
