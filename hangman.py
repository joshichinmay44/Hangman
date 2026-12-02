import os
import random
import re
import requests
import streamlit as st
import truststore

truststore.inject_into_ssl()

# --- Configuration & TMDB Setup ---
st.set_page_config(page_title="Team vs. Team Hangman", page_icon="🏆", layout="centered")

TMDB_API_KEY = st.secrets["TMDB_API_KEY"] if "TMDB_API_KEY" in st.secrets else os.environ.get("TMDB_API_KEY")
TMDB_BASE_URL = "https://api.themoviedb.org/3"

TMDB_CATEGORIES = {
    "🎬 Hindi Movies (All)": None,
    "🎬 Hindi Movies - Action": 28,
    "🎬 Hindi Movies - Comedy": 35,
    "🎬 Hindi Movies - Romance": 10749,
    "🎬 Hindi Movies - Thriller": 53,
}

STATIC_WORD_BANK = {
    "Tech & Work": ["STREAMLIT", "PYTHON", "DEPLOYMENT", "DATABASE", "ALGORITHM"],
    "Indias Capital Cities": [
        "DELHI", "AGARTALA", "IMPHAL", "MUMBAI", "CHENNAI",
        "KOLKATA", "BENGALURU", "HYDERABAD", "JAIPUR", "LUCKNOW"
    ],
}

ALL_CATEGORIES = list(TMDB_CATEGORIES.keys()) 

HANGMAN_STAGES = [
    "  +---+\n  |   |\n      |\n      |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n      |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n  |   |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|   |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n      |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n /    |\n      |\n=========",
    "  +---+\n  |   |\n  O   |\n /|\\  |\n / \\  |\n      |\n========="
]


def fetch_hindi_movie(category_label):
    """Fetches a popular Hindi movie and cast hint from TMDB."""
    genre_id = TMDB_CATEGORIES[category_label]
    params = {
        "api_key": TMDB_API_KEY,
        "with_original_language": "hi",
        "sort_by": "popularity.desc",
        "vote_count.gte": 50,
        "page": random.randint(1, 8),
    }
    if genre_id:
        params["with_genres"] = genre_id

    res = requests.get(f"{TMDB_BASE_URL}/discover/movie", params=params, timeout=10)
    res.raise_for_status()
    results = res.json().get("results", [])

    used = st.session_state.get("used_words", set())
    valid = [
        m for m in results
        if re.match(r"^[a-zA-Z\s]+$", m["title"]) and m["title"].upper() not in used
    ]
    chosen = random.choice(valid or results)

    # Fetch cast & director for optional hint
    details_res = requests.get(
        f"{TMDB_BASE_URL}/movie/{chosen['id']}",
        params={"api_key": TMDB_API_KEY, "append_to_response": "credits"},
        timeout=10,
    )
    details_res.raise_for_status()
    details = details_res.json()

    actors = [p["name"] for p in details.get("credits", {}).get("cast", [])[:3]]
    director = next(
        (p["name"] for p in details.get("credits", {}).get("crew", []) if p.get("job") == "Director"),
        "Unknown",
    )
    year = chosen.get("release_date", "")[:4]
    hint_text = f"Year: {year} | Director: {director} | Cast: {', '.join(actors)}"
    return chosen["title"].upper().strip(), hint_text


# --- Game State Management ---
def init_session():
    if "scores" not in st.session_state:
        st.session_state.scores = {"Team A": 0, "Team B": 0}
    if "team_names" not in st.session_state:
        st.session_state.team_names = ["Team A", "Team B"]
    if "current_turn" not in st.session_state:
        st.session_state.current_turn = 0  # 0 for Team 1, 1 for Team 2
    if "round_scored" not in st.session_state:
        st.session_state.round_scored = False
    if "selected_category" not in st.session_state:
        st.session_state.selected_category = ALL_CATEGORIES[0]
    if "used_words" not in st.session_state:
        st.session_state.used_words = set()
    if "show_hint" not in st.session_state:
        st.session_state.show_hint = False


def new_round(word=None, category=None, hint=""):
    category = category or st.session_state.selected_category

    if not word:
        if category in TMDB_CATEGORIES:
            try:
                word, hint = fetch_hindi_movie(category)
            except Exception as e:
                st.warning(f"TMDB fetch failed ({e}). Falling back to local word bank.")
                # category = "Indias Capital Cities"
                # word = random.choice(STATIC_WORD_BANK[category])
                # hint = "Indian State/UT Capital"
        else:
            pool = [w for w in STATIC_WORD_BANK[category] if w not in st.session_state.used_words]
            word = random.choice(pool or STATIC_WORD_BANK[category])
            hint = ""

    st.session_state.word = word.upper().strip()
    st.session_state.used_words.add(st.session_state.word)
    st.session_state.category = category
    st.session_state.movie_hint = hint
    st.session_state.show_hint = False
    st.session_state.guessed = set()
    st.session_state.wrong_guesses = 0
    st.session_state.max_wrong = len(HANGMAN_STAGES) - 1
    st.session_state.round_scored = False


init_session()
if "word" not in st.session_state:
    new_round()

# --- Sidebar: Host & Team Controls ---
with st.sidebar:
    st.header("👥 Team Settings")
    t1_name = st.text_input("Team 1 Name", value=st.session_state.team_names[0])
    t2_name = st.text_input("Team 2 Name", value=st.session_state.team_names[1])

    if [t1_name, t2_name] != st.session_state.team_names:
        old_t1, old_t2 = st.session_state.team_names
        st.session_state.scores = {
            t1_name: st.session_state.scores.pop(old_t1, 0),
            t2_name: st.session_state.scores.pop(old_t2, 0),
        }
        st.session_state.team_names = [t1_name, t2_name]
        st.rerun()

    st.divider()
    st.header("🕹️ Round Controls")
    selected_cat = st.selectbox("Pick a Category", ALL_CATEGORIES)
    st.session_state.selected_category = selected_cat

    if st.button("New Random Word", use_container_width=True):
        with st.spinner(f"Switching player..."):
            # new_round(category=sidebar_cat)
            new_round(category=selected_cat)
        st.rerun()

    st.subheader("Custom Word")
    custom_word = st.text_input("Enter secret word", type="password")
    custom_hint = st.text_input("Category / Hint", value="Team Trivia")
    if st.button("Start Custom Game", use_container_width=True) and custom_word:
        new_round(word=custom_word, category=custom_hint)
        st.rerun()

    st.divider()
    if st.button("Reset All Scores", use_container_width=True):
        st.session_state.scores = {t1_name: 0, t2_name: 0}
        st.session_state.used_words = set()
        st.rerun()

# --- Top Scoreboard ---
st.title("🏆 2-Player Hangman")

t1, t2 = st.session_state.team_names
active_team = st.session_state.team_names[st.session_state.current_turn]
next_team = st.session_state.team_names[1 - st.session_state.current_turn]

score_col1, score_col2 = st.columns(2)
with score_col1:
    st.metric(
        label=f"{'👉 ' if st.session_state.current_turn == 0 else ''}{t1}",
        value=f"{st.session_state.scores[t1]} pts",
    )
with score_col2:
    st.metric(
        label=f"{'👉 ' if st.session_state.current_turn == 1 else ''}{t2}",
        value=f"{st.session_state.scores[t2]} pts",
    )

# Turn Banner + Manual Switch
turn_col1, turn_col2 = st.columns([3, 1])
with turn_col1:
    st.info(f"**Current Turn:** {active_team}")
with turn_col2:
    if st.button("Switch Turn 🔄", use_container_width=True):
        st.session_state.current_turn = 1 - st.session_state.current_turn
        st.rerun()

st.divider()

# --- Main Game Board ---
cat_col1, cat_col2 = st.columns([3, 1])
with cat_col1:
    st.caption(f"**Category:** {st.session_state.category}")
with cat_col2:
    if st.session_state.movie_hint and not st.session_state.show_hint:
        if st.button("💡 Show Hint", use_container_width=True):
            st.session_state.show_hint = True
            st.session_state.wrong_guesses += 1
            st.rerun()

if st.session_state.show_hint and st.session_state.movie_hint:
    st.caption(f"🎬 **{st.session_state.movie_hint}**")

col1, col2 = st.columns([1, 2])

with col1:
    st.code(HANGMAN_STAGES[st.session_state.wrong_guesses], language=None)
    st.write(f"**Lives left:** {st.session_state.max_wrong - st.session_state.wrong_guesses}")

with col2:
    display_word = " ".join([
        char if (char in st.session_state.guessed or char == " ") else "_"
        for char in st.session_state.word
    ])
    st.markdown(f"## `{display_word}`")

    unique_letters = set(st.session_state.word.replace(" ", ""))
    won = unique_letters.issubset(st.session_state.guessed)
    lost = st.session_state.wrong_guesses >= st.session_state.max_wrong

    if won:
        if not st.session_state.round_scored:
            st.session_state.scores[active_team] += 1
            st.session_state.round_scored = True
            st.rerun()
        st.success(f"🎉 **{active_team}** solved it! (+1 pt) The word was **{st.session_state.word}**.")
        st.balloons()
    elif lost:
        st.error(f"💀 **{active_team}** ran out of lives! The word was **{st.session_state.word}**.")

    # Auto-switch & generate new word prompt right after win or loss
    if won or lost:
        st.markdown("---")
        next_cat = st.selectbox(
            f"Change category for {next_team}? (Keep current or pick new)",
            ALL_CATEGORIES,
            index=ALL_CATEGORIES.index(st.session_state.selected_category)
            if st.session_state.selected_category in ALL_CATEGORIES else 0,
            key="next_turn_category",
        )
        if st.button(f"Switch to {next_team} & Generate Word ➡️", type="primary", use_container_width=True):
            st.session_state.selected_category = next_cat
            st.session_state.current_turn = 1 - st.session_state.current_turn
            with st.spinner(f"Switching to {next_team} and fetching new word..."):
                new_round(category=next_cat)
            st.rerun()

# --- Keyboard Input ---
st.divider()
if not (won or lost):
    with st.form(key="keyboard_form", clear_on_submit=True):
        guess_input = st.text_input("Type a letter and press Enter", max_chars=1)
        submitted = st.form_submit_button("Guess")

        if submitted and guess_input:
            letter = guess_input.strip().upper()
            if not letter.isalpha():
                st.warning("Please enter a letter (A-Z).")
            elif letter in st.session_state.guessed:
                st.toast(f"'{letter}' was already guessed!", icon="⚠️")
            else:
                st.session_state.guessed.add(letter)
                if letter not in st.session_state.word:
                    st.session_state.wrong_guesses += 1
                st.rerun()

    if st.session_state.guessed:
        st.write("**Guessed:**", ", ".join(sorted(st.session_state.guessed)))
