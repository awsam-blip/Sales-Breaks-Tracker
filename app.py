
import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from pathlib import Path

st.set_page_config(
    page_title="Sales Breaks Tracker",
    page_icon="⏱️",
    layout="wide",
)

THRESHOLD_SECONDS = 70 * 60  # 1:10:00

STATUS_OPTIONS = ["Available", "On Break", "Lunch", "Meeting", "Training", "Offline Task"]

@st.cache_data
def load_agents():
    path = Path(__file__).parent / "sales_breaks_tracker.csv"
    df = pd.read_csv(path)
    df["Name"] = df["Name"].astype(str).str.strip()
    df["Status"] = df["Status"].astype(str).str.strip()
    return df[["Name", "Status"]].copy()

def now_ts():
    return datetime.now(timezone.utc).timestamp()

if "agents" not in st.session_state:
    df = load_agents()
    st.session_state.agents = df
    st.session_state.timers = {}  # name -> UTC timestamp when break/lunch started

def start_timer(name):
    if name not in st.session_state.timers:
        st.session_state.timers[name] = now_ts()

def stop_timer(name):
    st.session_state.timers.pop(name, None)

def elapsed(name):
    if name not in st.session_state.timers:
        return 0
    return max(0, int(now_ts() - st.session_state.timers[name]))

def fmt(seconds):
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

def change_status(name, new_status):
    old = st.session_state.agents.loc[
        st.session_state.agents["Name"] == name, "Status"
    ].iloc[0]

    st.session_state.agents.loc[
        st.session_state.agents["Name"] == name, "Status"
    ] = new_status

    if new_status in ("On Break", "Lunch"):
        if old not in ("On Break", "Lunch"):
            start_timer(name)
    else:
        stop_timer(name)

st.title("⏱️ Sales Breaks Tracker")
st.caption("Live break monitoring • exceedance threshold: 1:10:00")

# Refresh / export controls
c1, c2, c3 = st.columns([1, 1, 4])
with c1:
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()
with c2:
    export = st.session_state.agents.copy()
    export["Break Timer"] = export["Name"].apply(lambda n: fmt(elapsed(n)))
    st.download_button(
        "⬇️ Export CSV",
        export.to_csv(index=False).encode("utf-8"),
        file_name="sales_breaks_tracker_export.csv",
        mime="text/csv",
        use_container_width=True,
    )

df = st.session_state.agents.copy()
df["Elapsed"] = df["Name"].apply(elapsed)
df["Exceeded"] = (
    df["Status"].isin(["On Break", "Lunch"]) &
    (df["Elapsed"] > THRESHOLD_SECONDS)
)

available = int((df["Status"] == "Available").sum())
on_break = int((df["Status"] == "On Break").sum())
lunch = int((df["Status"] == "Lunch").sum())
exceeded = int(df["Exceeded"].sum())

m1, m2, m3, m4 = st.columns(4)
m1.metric("👥 Total Agents", len(df))
m2.metric("🟢 Available", available)
m3.metric("🟡 On Break / Lunch", on_break + lunch)
m4.metric("🔴 Exceeded 1:10:00", exceeded)

st.divider()

search = st.text_input("🔎 Search agent", placeholder="Type an agent name...")
status_filter = st.multiselect(
    "Filter by status",
    STATUS_OPTIONS,
    default=["Available", "On Break", "Lunch"],
)

view = df.copy()
if search:
    view = view[view["Name"].str.contains(search, case=False, na=False)]
if status_filter:
    view = view[view["Status"].isin(status_filter)]

st.subheader("Agent Status")

# Auto-refresh every second while a timer is active.
active_timers = any(
    st.session_state.agents["Name"].isin(st.session_state.timers)
)
if active_timers:
    st.markdown(
        '<meta http-equiv="refresh" content="1">',
        unsafe_allow_html=True
    )

for _, row in view.iterrows():
    name = row["Name"]
    status = row["Status"]
    seconds = elapsed(name)
    is_timed = status in ("On Break", "Lunch")
    is_exceeded = is_timed and seconds > THRESHOLD_SECONDS

    cols = st.columns([2.5, 1.5, 1.4, 1.8, 1.6])
    with cols[0]:
        st.write(f"**{name}**")
    with cols[1]:
        new_status = st.selectbox(
            "Status",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(status) if status in STATUS_OPTIONS else 0,
            key=f"status_{name}",
            label_visibility="collapsed",
        )
    with cols[2]:
        st.write(fmt(seconds) if is_timed else "—")
    with cols[3]:
        if is_exceeded:
            st.error("EXCEEDED")
        elif is_timed and seconds >= 60 * 60:
            st.warning("Approaching limit")
        elif is_timed:
            st.success("Within limit")
        else:
            st.write("—")
    with cols[4]:
        if new_status != status:
            change_status(name, new_status)
            st.rerun()

st.divider()
st.info(
    "The 1:10:00 timer starts when an agent is changed to On Break or Lunch. "
    "This starter version keeps live timer state in the current app session. "
    "Use Export CSV to save the current snapshot."
)

with st.expander("How to use"):
    st.markdown(
        """
1. Search for an agent.
2. Change their status to **On Break** or **Lunch**.
3. The timer starts automatically.
4. At **1:10:01**, the agent is marked **EXCEEDED**.
5. Change the agent back to **Available** (or another status) to stop the timer.
6. Use **Export CSV** to save the current snapshot.
        """
    )
