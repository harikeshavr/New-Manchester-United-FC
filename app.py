from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="FPL League Dashboard", page_icon="⚽", layout="wide")

DATA_FILE = Path(__file__).with_name("fpl_master.xlsx")

@st.cache_data(show_spinner=False)
def load_long_data(path: str) -> pd.DataFrame:
    raw = pd.read_excel(path, sheet_name=0, header=3)
    raw = raw.rename(columns={"Name": "Player", "Team Name": "Team"})
    raw = raw[raw["Player"].notna()].copy()
    raw["Player"] = raw["Player"].astype(str).str.replace("\u00a0", " ", regex=False).str.strip()
    raw["Team"] = raw["Team"].fillna("").astype(str).str.strip()

    gw_cols = [c for c in raw.columns if isinstance(c, str) and c.upper().startswith("GW") and c[2:].isdigit()]
    long = raw.melt(
        id_vars=["Player", "Team"],
        value_vars=gw_cols,
        var_name="Gameweek",
        value_name="Points",
    )
    long["GW"] = long["Gameweek"].str.extract(r"(\d+)").astype(int)
    long["Points"] = pd.to_numeric(long["Points"], errors="coerce")
    long = long.dropna(subset=["Points"]).copy()
    long["Points"] = long["Points"].astype(int)
    return long[["Player", "Team", "GW", "Points"]].sort_values(["GW", "Player"])


def season_snapshot(long: pd.DataFrame, selected_gw: int) -> pd.DataFrame:
    current = long[long["GW"] == selected_gw][["Player", "Team", "Points"]].copy()
    current = current.rename(columns={"Points": "GW Points"})
    cumulative = (
        long[long["GW"] <= selected_gw]
        .groupby(["Player", "Team"], as_index=False)["Points"]
        .sum()
        .rename(columns={"Points": "Cumulative Points"})
    )
    result = current.merge(cumulative, on=["Player", "Team"], how="outer")
    result["GW Points"] = result["GW Points"].fillna(0).astype(int)
    result["Cumulative Points"] = result["Cumulative Points"].fillna(0).astype(int)
    result["GW Rank"] = result["GW Points"].rank(method="min", ascending=False).astype(int)
    result["Overall Rank"] = result["Cumulative Points"].rank(method="min", ascending=False).astype(int)

    if selected_gw > int(long["GW"].min()):
        prev = (
            long[long["GW"] < selected_gw]
            .groupby(["Player", "Team"], as_index=False)["Points"]
            .sum()
            .rename(columns={"Points": "Prev Total"})
        )
        prev["Prev Rank"] = prev["Prev Total"].rank(method="min", ascending=False).astype(int)
        result = result.merge(prev[["Player", "Team", "Prev Rank"]], on=["Player", "Team"], how="left")
        result["Rank Movement"] = result["Prev Rank"] - result["Overall Rank"]
    else:
        result["Prev Rank"] = pd.NA
        result["Rank Movement"] = pd.NA
    return result


def movement_label(v):
    if pd.isna(v):
        return "—"
    v = int(v)
    if v > 0:
        return f"▲ {v}"
    if v < 0:
        return f"▼ {abs(v)}"
    return "—"


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


long = load_long_data(str(DATA_FILE))
if long.empty:
    st.error("No populated gameweek scores were found in fpl_master.xlsx.")
    st.stop()

available_gws = sorted(long["GW"].unique().tolist())
latest_gw = max(available_gws)

st.title("⚽ FPL League Dashboard")
st.caption("Gameweek performance and the cumulative season race — together in one view.")

selected_gw = st.selectbox(
    "Choose gameweek",
    options=available_gws,
    index=len(available_gws) - 1,
    format_func=lambda x: f"GW{x}",
)

snapshot = season_snapshot(long, selected_gw)
leaderboard = snapshot.sort_values(["Overall Rank", "Cumulative Points", "GW Points"], ascending=[True, False, False]).copy()
gw_leaders = snapshot.sort_values(["GW Rank", "GW Points", "Cumulative Points"], ascending=[True, False, False]).copy()

# KPI strip
scores = snapshot["GW Points"]
c1, c2, c3, c4 = st.columns(4)
c1.metric(f"GW{selected_gw} average", f"{scores.mean():.1f}")
c2.metric("Highest", f"{scores.max():.0f}")
c3.metric("Lowest", f"{scores.min():.0f}")
c4.metric("Median", f"{scores.median():.1f}")

st.subheader(f"🏅 GW{selected_gw} Podium")
podium = gw_leaders.head(3).reset_index(drop=True)
medals = ["🥇", "🥈", "🥉"]
cols = st.columns(3)
for i, col in enumerate(cols):
    if i < len(podium):
        row = podium.iloc[i]
        with col:
            st.markdown(
                f"""
                <div style="border:1px solid rgba(128,128,128,.25);border-radius:16px;padding:18px;text-align:center;min-height:180px">
                    <div style="font-size:34px">{medals[i]}</div>
                    <div style="font-size:20px;font-weight:700">{row['Player']}</div>
                    <div style="opacity:.75">{row['Team']}</div>
                    <div style="font-size:30px;font-weight:800;margin-top:8px">{int(row['GW Points'])} pts</div>
                    <div style="opacity:.7">Overall: {ordinal(int(row['Overall Rank']))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

st.subheader("🏆 Overall Leaderboard")
search = st.text_input("Manager search", placeholder="Type a manager or team name…")
view = leaderboard.copy()
if search:
    mask = view["Player"].str.contains(search, case=False, na=False) | view["Team"].str.contains(search, case=False, na=False)
    view = view[mask]

view["Movement"] = view["Rank Movement"].apply(movement_label)
view = view[["Overall Rank", "Player", "Team", "GW Rank", "GW Points", "Cumulative Points", "Movement"]]
st.dataframe(
    view,
    use_container_width=True,
    hide_index=True,
    column_config={
        "Overall Rank": st.column_config.NumberColumn("Overall Rank", format="%d"),
        "GW Rank": st.column_config.NumberColumn(f"GW{selected_gw} Rank", format="%d"),
        "GW Points": st.column_config.NumberColumn(f"GW{selected_gw} Points", format="%d"),
        "Cumulative Points": st.column_config.NumberColumn("Overall Points", format="%d"),
        "Movement": st.column_config.TextColumn("Overall Rank Δ"),
    },
)

st.subheader("📊 Gameweek vs Cumulative Points")
chart_df = leaderboard.sort_values("Overall Rank").copy()
fig = go.Figure()
fig.add_trace(go.Bar(
    x=chart_df["Player"], y=chart_df["GW Points"], name=f"GW{selected_gw} points"
))
fig.add_trace(go.Scatter(
    x=chart_df["Player"], y=chart_df["Cumulative Points"], name="Cumulative points",
    mode="lines+markers", yaxis="y2"
))
fig.update_layout(
    height=480,
    margin=dict(l=20, r=20, t=20, b=20),
    xaxis_title=None,
    yaxis=dict(title=f"GW{selected_gw} points"),
    yaxis2=dict(title="Cumulative points", overlaying="y", side="right"),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("👤 Individual Manager Profile")
manager_options = leaderboard["Player"].tolist()
selected_manager = st.selectbox("Choose manager", manager_options)
profile = snapshot[snapshot["Player"] == selected_manager].iloc[0]

p1, p2, p3, p4 = st.columns(4)
p1.metric("Overall Rank", f"#{int(profile['Overall Rank'])}", movement_label(profile["Rank Movement"]))
p2.metric(f"GW{selected_gw} Rank", f"#{int(profile['GW Rank'])}")
p3.metric(f"GW{selected_gw} Points", f"{int(profile['GW Points'])}")
p4.metric("Overall Points", f"{int(profile['Cumulative Points'])}")
st.caption(f"{profile['Player']} · {profile['Team']}")

manager_hist = long[(long["Player"] == selected_manager) & (long["GW"] <= selected_gw)].sort_values("GW").copy()
manager_hist["Cumulative Points"] = manager_hist["Points"].cumsum()
manager_hist["Gameweek"] = "GW" + manager_hist["GW"].astype(str)

mfig = go.Figure()
mfig.add_trace(go.Bar(x=manager_hist["Gameweek"], y=manager_hist["Points"], name="GW points"))
mfig.add_trace(go.Scatter(x=manager_hist["Gameweek"], y=manager_hist["Cumulative Points"], mode="lines+markers", name="Cumulative"))
mfig.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20), legend=dict(orientation="h"))
st.plotly_chart(mfig, use_container_width=True)

st.subheader("📈 Season Progression")
# Compute overall rank after every populated gameweek.
all_players = long[["Player", "Team"]].drop_duplicates()
progress_rows = []
for gw in available_gws:
    totals = (
        long[long["GW"] <= gw]
        .groupby(["Player", "Team"], as_index=False)["Points"]
        .sum()
        .rename(columns={"Points": "Cumulative Points"})
    )
    totals["Overall Rank"] = totals["Cumulative Points"].rank(method="min", ascending=False).astype(int)
    totals["GW"] = gw
    progress_rows.append(totals)
progress = pd.concat(progress_rows, ignore_index=True)

# Default to top 10 overall, with optional manager selection.
top10 = leaderboard.head(10)["Player"].tolist()
selected_progress = st.multiselect(
    "Managers to compare",
    options=leaderboard["Player"].tolist(),
    default=top10,
    max_selections=12,
)
if selected_progress:
    prog = progress[progress["Player"].isin(selected_progress)].copy()
    rfig = px.line(prog, x="GW", y="Overall Rank", color="Player", markers=True)
    rfig.update_yaxes(autorange="reversed", dtick=1, title="Overall Rank")
    rfig.update_xaxes(dtick=1, title="Gameweek")
    rfig.update_layout(height=520, margin=dict(l=20, r=20, t=20, b=20), legend_title=None)
    st.plotly_chart(rfig, use_container_width=True)
else:
    st.info("Choose at least one manager to display the season progression chart.")

st.caption(f"Data source: fpl_master.xlsx · Latest populated gameweek: GW{latest_gw}")
