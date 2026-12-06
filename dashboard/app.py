"""Chess stats dashboard: record, how I lose, missed chances, openings."""
import os

import numpy as np
import pandas as pd
import psycopg2
import streamlit as st

st.set_page_config(page_title="Chess stats", layout="wide")

COLUMNS = [
    "game_id", "played_at", "time_class", "color", "own_rating", "opp_rating",
    "outcome", "term_type", "eco_code", "eco_name", "max_eval", "max_eval_late",
    "first_blunder_ply", "blunders", "n_moves",
]


@st.cache_data(ttl=300)
def load_games():
    conn = psycopg2.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=os.environ.get("DB_PORT", "5433"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT {', '.join(COLUMNS)} FROM game_summary WHERE outcome IS NOT NULL"
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["played_at"] = pd.to_datetime(df["played_at"], utc=True)
    for c in ["max_eval", "max_eval_late", "first_blunder_ply", "own_rating", "opp_rating"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def summarize(frame, keys):
    t = frame.groupby(keys).agg(
        games=("win", "size"),
        wins=("win", "sum"),
        draws=("draw", "sum"),
        losses=("loss", "sum"),
    )
    t["score %"] = ((t.wins + 0.5 * t.draws) / t.games * 100).round(1)
    return t


df = load_games()
st.title("Chess stats")

# ---- sidebar filters ----
all_tc = sorted(df.time_class.unique())
tcs = st.sidebar.multiselect(
    "Time class", all_tc, default=[c for c in ["rapid", "blitz", "bullet"] if c in all_tc]
)
colors = st.sidebar.multiselect("Color", ["white", "black"], default=["white", "black"])
period = st.sidebar.selectbox(
    "Period", ["All time", "Last 365 days", "Last 90 days", "Last 30 days"]
)
win_thr = st.sidebar.slider("Count as winning if eval >= (cp)", 150, 600, 300, 50)
hold_thr = st.sidebar.slider("Count as holdable if eval >= (cp)", -150, 50, -50, 25)

d = df[df.time_class.isin(tcs) & df.color.isin(colors)]
days = {"All time": None, "Last 365 days": 365, "Last 90 days": 90, "Last 30 days": 30}[period]
if days:
    d = d[d.played_at >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)]
if d.empty:
    st.warning("No games match these filters.")
    st.stop()

d = d.assign(
    win=(d.outcome == "win").astype(int),
    draw=(d.outcome == "draw").astype(int),
    loss=(d.outcome == "loss").astype(int),
    month=d.played_at.dt.strftime("%Y-%m"),
)

L = d[d.loss == 1].copy()
L["kind"] = np.select(
    [L.max_eval >= win_thr, L.max_eval_late >= hold_thr],
    ["Blown win", "Held equal late, then lost"],
    default="Outplayed or never recovered",
)

tab_over, tab_lose, tab_miss, tab_open = st.tabs(
    ["Overview", "How I lose", "Missed chances", "Openings"]
)

# ---- overview ----
with tab_over:
    n = len(d)
    wins, draws, losses = int(d.win.sum()), int(d.draw.sum()), int(d.loss.sum())
    a, b, c, e = st.columns(4)
    a.metric("Games", n)
    b.metric("Wins", wins)
    c.metric("Draws", draws)
    e.metric("Losses", losses)
    st.caption(f"Score {(wins + 0.5 * draws) / n:.1%} (win = 1, draw = 0.5)")

    st.subheader("By time class and color")
    st.dataframe(summarize(d, ["time_class", "color"]).reset_index(), hide_index=True)

    st.subheader("Score % by month")
    st.line_chart(summarize(d, "month")["score %"])

    st.subheader("Average rating by month")
    st.line_chart(d.groupby(["month", "time_class"])["own_rating"].mean().unstack())

# ---- how I lose ----
with tab_lose:
    if L.empty:
        st.info("No losses in this selection.")
    else:
        st.subheader("How the losses ended")
        t = L.term_type.value_counts()
        st.bar_chart(t)
        st.dataframe(
            pd.DataFrame({"losses": t, "% of losses": (t / len(L) * 100).round(1)}).rename_axis("how"),
        )
        if (L.term_type == "other").mean() > 0.1:
            st.caption("'other' is over 10% of losses: the termination text has patterns I don't recognize yet.")

        st.subheader("What kind of loss")
        k = L.kind.value_counts()
        st.dataframe(
            pd.DataFrame({"losses": k, "% of losses": (k / len(L) * 100).round(1)}).rename_axis("kind"),
        )
        st.caption(
            "Blown win: your eval reached the winning line at some point. "
            "Held equal late: you were still holdable after move 15 or so, then lost."
        )

        st.subheader("When the first big blunder (200+ cp) came")
        move_no = (L.first_blunder_ply + 1) // 2
        labels = ["1-10", "11-20", "21-30", "31-40", "41-60", "61+"]
        timing = (
            pd.cut(move_no, bins=[0, 10, 20, 30, 40, 60, 500], labels=labels)
            .astype("object")
            .fillna("no 200+ cp blunder")
        )
        st.bar_chart(timing.value_counts().reindex(labels + ["no 200+ cp blunder"], fill_value=0))

        st.subheader("Who you lose to")
        gap = L.opp_rating - L.own_rating
        who = pd.Series(
            np.select([gap < -50, gap > 50], ["Opponent 50+ lower", "Opponent 50+ higher"], default="Within 50"),
            index=L.index,
        )
        w = who.value_counts()
        st.dataframe(
            pd.DataFrame({"losses": w, "% of losses": (w / len(L) * 100).round(1)}).rename_axis("opponent"),
        )

# ---- missed chances ----
with tab_miss:
    blown = L[L.kind == "Blown win"]
    held = L[L.kind == "Held equal late, then lost"]
    missed_draw_wins = d[(d.draw == 1) & (d.max_eval >= win_thr)]
    a, b, c = st.columns(3)
    a.metric("Losses from a winning position", len(blown))
    b.metric("Losses that were holdable late", len(held))
    c.metric("Draws that were winning", len(missed_draw_wins))
    if len(L):
        st.caption(
            f"{len(blown) / len(L):.0%} of losses were blown wins, "
            f"{len(held) / len(L):.0%} were games you could still have held."
        )

    st.subheader("Biggest blown leads")
    top = blown.sort_values("max_eval", ascending=False).head(25)
    view = pd.DataFrame(
        {
            "date": top.played_at.dt.strftime("%Y-%m-%d"),
            "time": top.time_class,
            "color": top.color,
            "opening": top.eco_name,
            "peak eval": (top.max_eval.clip(upper=1500) / 100).round(1),
            "first 200+ cp blunder (move)": ((top.first_blunder_ply + 1) // 2).astype("Int64"),
            "ended": top.term_type,
        }
    )
    st.dataframe(view, hide_index=True)
    st.caption("Peak eval is in pawns from your side, capped at +15 (mates count as +15).")

# ---- openings ----
with tab_open:
    side = st.radio("Playing as", ["white", "black"], horizontal=True)
    min_games = st.slider("Minimum games for the score tables", 3, 50, 10)
    o = d[d.color == side]
    if o.empty:
        st.info("No games as that color with the current filters.")
    else:
        names = o.groupby("eco_code")["eco_name"].agg(
            lambda s: s.mode().iat[0] if len(s.mode()) else ""
        )
        t = summarize(o, "eco_code").join(names.rename("opening")).reset_index()
        t = t[["opening", "eco_code", "games", "wins", "draws", "losses", "score %"]]

        st.subheader("Openings you lose most often")
        st.dataframe(t.sort_values("losses", ascending=False).head(15), hide_index=True)

        big = t[t.games >= min_games]
        st.subheader("Weakest results")
        st.dataframe(big.sort_values("score %").head(15), hide_index=True)
        st.subheader("Strongest results")
        st.dataframe(big.sort_values("score %", ascending=False).head(10), hide_index=True)
        st.caption("Scores under about 30 games are noisy: treat them as hints, not verdicts.")
