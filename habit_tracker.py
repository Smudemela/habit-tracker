import calendar
import json
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_FILE = Path(__file__).parent / "habit_data.json"
DEFAULT_HABITS = [
    "Wake up at 05:00 ⏰", "Gym 💪", "Reading / Learning 📖", "Day Planning 🗓️",
    "Budget Tracking 💰", "Project Work 🎯", "No Alcohol 🍾",
    "Social Media Detox 🌿", "Goal Journaling 📒", "Cold Shower 🚿",
]

st.set_page_config(page_title="Habit Tracker", page_icon="✅", layout="wide")


def header(text):
    """Black title bar, like the ones in the spreadsheet."""
    st.markdown(
        f"<div style='background:#000;color:#fff;text-align:center;"
        f"font-weight:700;padding:6px;margin:8px 0'>{text}</div>",
        unsafe_allow_html=True,
    )


def percent_chart(df, label, color, kind="bar", height=220):
    """A chart whose side axis always runs from 0% to 100%."""
    base = alt.Chart(pd.DataFrame({label: df.index.astype(str), "Progress": df.iloc[:, 0].values}))
    mark = base.mark_area(color=color) if kind == "area" else base.mark_bar(color=color)
    st.altair_chart(
        mark.encode(
            x=alt.X(f"{label}:N", sort=None, title=None),
            y=alt.Y("Progress:Q", scale=alt.Scale(domain=[0, 100]), title="%"),
        ).properties(height=height),
        use_container_width=True,
    )


def load():
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text())
    return {"habits": DEFAULT_HABITS}


data = load()
today = date.today()

# ---------- Settings (left sidebar) ----------
with st.sidebar:
    header("SETTINGS")
    year = st.number_input("Year", 2026, 2035, today.year)
    month = st.selectbox(
        "Month", range(1, 13), index=today.month - 1,
        format_func=lambda m: calendar.month_name[m],
    )
    text = st.text_area("Habits (one per line)", "\n".join(data["habits"]), height=260)

habits = list(dict.fromkeys(h.strip() for h in text.splitlines() if h.strip()))
if not habits:
    st.info("Add at least one habit in the sidebar.")
    st.stop()

month_key = f"{year}-{month:02d}"
saved = data.get(month_key, {})
days = range(1, calendar.monthrange(year, month)[1] + 1)
columns = [f"{calendar.day_abbr[date(year, month, d).weekday()][:2]} {d}" for d in days]

# ---------- Load the grids only when the month or habit list changes ----------
view = (month_key, tuple(habits))
if st.session_state.get("view") != view:
    checks = saved.get("checks", {})
    st.session_state.grid = pd.DataFrame(
        [[d in checks.get(h, []) for d in days] for h in habits],
        index=habits, columns=columns,
    )
    st.session_state.wellness = pd.DataFrame(
        [saved.get("mood", [None] * len(days)), saved.get("sleep", [None] * len(days))],
        index=["Mood (1-10)", "Hours of sleep"], columns=columns, dtype=float,
    )
    st.session_state.view = view
    st.session_state.version = st.session_state.get("version", 0) + 1

# Top of the page is filled in after we know which boxes are checked
top = st.container()

header("My habits")
grid = st.data_editor(
    st.session_state.grid,
    key=f"grid{st.session_state.version}",
    column_config={c: st.column_config.CheckboxColumn(c, width="small") for c in columns},
    height=36 * (len(habits) + 1) + 3,
)

done = grid.sum().astype(int)
percent = (done / len(habits) * 100).round().astype(int)
st.dataframe(pd.DataFrame(
    [percent.astype(str) + "%", done.astype(str), (len(habits) - done).astype(str)],
    index=["Progress", "Done", "Not done"],
))

header("Overall wellness")
wellness = st.data_editor(
    st.session_state.wellness,
    key=f"well{st.session_state.version}",
    column_config={c: st.column_config.NumberColumn(c, min_value=0, max_value=24, width="small") for c in columns},
)
chart = wellness.T
chart.index = list(days)
chart.columns = ["Mood", "Hours of sleep"]
st.line_chart(chart, color=["#6b8e3d", "#000000"])

# ---------- Summary and progress charts ----------
with top:
    st.title(f"{calendar.month_name[month]} {year}")
    total = int(done.sum())
    possible = len(habits) * len(days)
    a, b, c = st.columns([1, 1, 2])
    a.metric("Number of habits", len(habits))
    b.metric("Completed habits", total)
    c.progress(total / possible, text=f"Progress: {total / possible:.0%}")

    daily = pd.DataFrame({"Progress %": percent.values}, index=list(days))
    weekly = daily.groupby((daily.index - 1) // 7 + 1).mean()
    weekly.index = [f"Week {w}" for w in weekly.index]

    left, right = st.columns([3, 1])
    with left:
        header("Daily progress")
        percent_chart(daily, "Day", "#000000")
    with right:
        header("Weekly progress")
        percent_chart(weekly, "Week", "#000000")
    percent_chart(daily, "Day", "#8fae6b", kind="area", height=180)

# ---------- Save ----------
data["habits"] = habits
data[month_key] = {
    "checks": {h: [d for d, on in zip(days, grid.loc[h]) if on] for h in habits},
    "mood": [None if pd.isna(x) else x for x in wellness.iloc[0]],
    "sleep": [None if pd.isna(x) else x for x in wellness.iloc[1]],
}
DATA_FILE.write_text(json.dumps(data, indent=2))
