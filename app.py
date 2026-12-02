
import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import sqlite3

from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Champions League Analytics",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ UEFA Champions League Analytics")
st.subheader("2026–27 Season | Performance Intelligence")

@st.cache_data(ttl=300)
def get_live_data():
    try:
        df, timestamp = fetch_standings()
        return df, timestamp, None
    except Exception as e:
        return None, None, str(e)


def fetch_standings():


    response = requests.get(
        "https://sportscore.com/api/widget/standings/",
        params={
            "sport": "football",
            "slug": "uefa-champions-league"
        },
        timeout=30
    )

    if response.status_code == 429:
        raise RuntimeError(
            "API rate limit reached. Using saved data."
        )

    response.raise_for_status()
    data = response.json()

    df = pd.DataFrame(data["tables"][0]["rows"])

    df = df[[
        "pos", "team", "p", "w", "d", "l",
        "gf", "ga", "gd", "pts"
    ]]

    df.columns = [
        "Position", "Team", "Played", "Wins",
        "Draws", "Losses", "Goals For",
        "Goals Against", "Goal Difference", "Points"
    ]

    if len(df) != 36 or df["Team"].duplicated().any():
        raise ValueError("Standings failed validation")

    if df.isnull().any().any():
        raise ValueError("Missing data detected")

    if df["Goals For"].sum() != df["Goals Against"].sum():
        raise ValueError("Goal totals do not match")

    played = df["Played"].replace(0, float("nan"))

    df["Win Percentage"] = (
        df["Wins"] / played * 100
    ).round(2)

    df["Goals Per Game"] = (
        df["Goals For"] / played
    ).round(2)

    df["Conceded Per Game"] = (
        df["Goals Against"] / played
    ).round(2)

    df["Points Per Game"] = (
        df["Points"] / played
    ).round(2)

    df["Points Efficiency"] = (
        df["Points"] / (played * 3) * 100
    ).round(2)

    with sqlite3.connect("champions_league.db") as conn:
        df.to_sql(
            "team_standings",
            conn,
            if_exists="replace",
            index=False
        )

    timestamp = datetime.now(
        ZoneInfo("America/Chicago")
    )

    with sqlite3.connect("champions_league.db") as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS refresh_metadata (
                id INTEGER PRIMARY KEY,
                last_refresh TEXT
            )
        """)

        conn.execute("""
            INSERT OR REPLACE INTO refresh_metadata
            (id, last_refresh)
            VALUES (1, ?)
        """, (timestamp.isoformat(),))

    return df, timestamp


@st.fragment(run_every="300s")
def dashboard():

    try:
        df, timestamp, error = get_live_data()

        if error is not None:
            raise RuntimeError(error)
        st.success("API connection active")

    except Exception:
        try:
            with sqlite3.connect("champions_league.db") as conn:
                df = pd.read_sql_query(
                    "SELECT * FROM team_standings", conn
                )

                metadata = conn.execute(
                    "SELECT last_refresh FROM refresh_metadata WHERE id = 1"
                ).fetchone()

            timestamp = datetime.fromisoformat(metadata[0])

            st.warning(
                "API temporarily unavailable. Displaying saved standings."
            )

        except Exception:
            st.error("No saved standings are available.")
            return

    st.caption(
        "Last successful refresh: "
        + timestamp.strftime("%b %d, %Y | %I:%M:%S %p %Z")
    )

    st.caption("Standings refresh every 5 minutes")

    total_teams = len(df)
    total_matches = int(df["Played"].sum() / 2)
    total_goals = int(df["Goals For"].sum())

    goals_per_match = (
        round(total_goals / total_matches, 2)
        if total_matches else 0
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Teams", total_teams)
    c2.metric("Matches Played", total_matches)
    c3.metric("Total Goals", total_goals)
    c4.metric("Goals per Match", goals_per_match)

    st.divider()

    st.header("🏆 League Standings")

    st.dataframe(
        df.sort_values("Position"),
        hide_index=True,
        use_container_width=True
    )

    st.header("📊 Team Performance Analytics")

    c1, c2 = st.columns(2)

    with c1:
        attack = df.nlargest(10, "Goals For")

        fig = px.bar(
            attack,
            x="Team",
            y="Goals For",
            title="Top 10 Attacking Teams",
            color="Goals For",
            color_continuous_scale="Blues"
        )

        st.plotly_chart(fig, use_container_width=True)

    with c2:
        defense = df.nsmallest(10, "Goals Against")

        fig = px.bar(
            defense,
            x="Team",
            y="Goals Against",
            title="Top 10 Defensive Teams",
            color="Goals Against",
            color_continuous_scale="Greens"
        )

        st.plotly_chart(fig, use_container_width=True)

    st.header("📈 Performance Efficiency")

    fig = px.scatter(
        df,
        x="Goals Per Game",
        y="Points Per Game",
        size="Points",
        color="Win Percentage",
        hover_name="Team",
        title="Offensive Performance vs Points Earned"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.header("🔍 Individual Team Analysis")

    selected_team = st.selectbox(
        "Select a team",
        sorted(df["Team"].unique())
    )

    team = df[df["Team"] == selected_team].iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("League Position", int(team["Position"]))
    c2.metric("Points", int(team["Points"]))
    c3.metric("Win Rate", f'{team["Win Percentage"]}%')
    c4.metric(
        "Points Efficiency",
        f'{team["Points Efficiency"]}%'
    )

    st.divider()

    st.markdown("Data provided by [SportScore](https://sportscore.com/)")
    st.caption("Independent portfolio project. Not affiliated with UEFA.")


dashboard()



@st.fragment(run_every="60s")
def match_center():

    st.divider()
    st.header("⚽ Champions League Match Center")

    with sqlite3.connect("champions_league.db") as conn:
        matches = pd.read_sql_query(
            "SELECT * FROM matches", conn
        )

    matches["Kickoff"] = pd.to_datetime(
        matches["time"], utc=True
    ).dt.tz_convert("America/Chicago")

    matches["Date"] = matches["Kickoff"].dt.strftime(
        "%b %d, %Y"
    )

    matches["Kickoff Time"] = matches["Kickoff"].dt.strftime(
        "%I:%M %p"
    )

    completed = matches[matches["status"] == "finished"]

    upcoming = matches[matches["status"] == "upcoming"]

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Fixtures Collected", len(matches))
    c2.metric("Completed Matches", len(completed))
    c3.metric("Upcoming Fixtures", len(upcoming))

    teams = sorted(
        set(matches["home"]) | set(matches["away"])
    )

    selected = st.selectbox(
        "Filter matches by team",
        ["All Teams"] + teams,
        key="match_team_filter"
    )

    if selected != "All Teams":
        matches = matches[
            (matches["home"] == selected) |
            (matches["away"] == selected)
        ]

    tab1, tab2, tab3 = st.tabs([
        "🔴 Live Scores",
        "📅 Upcoming Fixtures",
        "✅ Completed Results"
    ])

    with tab1:

        try:
            response = requests.get(
                "https://sportscore.com/api/widget/matches/",
                params={
                    "sport": "football",
                    "limit": 50
                },
                timeout=30
            )

            response.raise_for_status()

            live = [
                m for m in response.json()["matches"]
                if m.get("competition_slug")
                == "uefa-champions-league"
                and m.get("status") == "live"
            ]

            if selected != "All Teams":
                live = [
                    m for m in live
                    if selected in [m["home"], m["away"]]
                ]

            if not live:
                st.info(
                    "No live Champions League matches "
                    "found in the current API feed."
                )

            for match in live:

                st.subheader(
                    f'{match["home"]} '
                    f'{match["home_score"]} - '
                    f'{match["away_score"]} '
                    f'{match["away"]}'
                )

                st.caption(
                    f'Match status: {match["status_text"]}'
                )

                st.divider()

        except Exception as e:
            st.warning(f"Live feed unavailable: {e}")

    with tab2:

        fixtures = matches[
            matches["status"] == "upcoming"
        ].sort_values("Kickoff")

        st.dataframe(
            fixtures[[
                "Date", "Kickoff Time",
                "home", "away", "status_text"
            ]].rename(columns={
                "home": "Home Team",
                "away": "Away Team",
                "status_text": "Status"
            }),
            hide_index=True,
            use_container_width=True
        )

    with tab3:

        results = matches[
            matches["status"] == "finished"
        ].sort_values("Kickoff", ascending=False)

        st.dataframe(
            results[[
                "Date", "home", "home_score",
                "away_score", "away"
            ]].rename(columns={
                "home": "Home Team",
                "home_score": "Home Goals",
                "away_score": "Away Goals",
                "away": "Away Team"
            }),
            hide_index=True,
            use_container_width=True
        )

    st.caption("All kickoff times are in Central Time.")

    st.caption(
        "Historical results and fixtures use the saved "
        "SQL database. Live scores use the API."
    )

    st.markdown(
        "Data provided by [SportScore](https://sportscore.com/)"
    )


match_center()



from sync_matches import sync_matches


@st.cache_data(ttl=1800)
def automatic_sync():
    sync_matches()
    return datetime.now(
        ZoneInfo("America/Chicago")
    )


@st.fragment(run_every="60s")
def synchronization_status():

    st.divider()
    st.header("Data Pipeline Monitor")

    try:
        last_sync = automatic_sync()

        st.success("Match synchronization executed")

        st.write(
            "Last synchronization attempt:",
            last_sync.strftime("%b %d, %Y | %I:%M:%S %p %Z")
        )

        st.caption(
            "Match synchronization runs every 30 minutes "
            "while the dashboard is active."
        )

    except Exception as e:
        st.warning(f"Synchronization unavailable: {e}")


synchronization_status()



from historical import get_historical_data


@st.fragment(run_every="60s")
def historical_dashboard():

    st.divider()
    st.header("📈 Historical Performance Analytics")

    history = get_historical_data()

    selected_teams = st.multiselect(
        "Select teams to compare",
        sorted(history["Team"].unique()),
        default=["Real Madrid", "Arsenal", "FC Barcelona"]
    )

    if not selected_teams:
        st.info("Select at least one team.")
        return

    filtered = history[
        history["Team"].isin(selected_teams)
    ]

    # Cumulative points chart

    fig = px.line(
        filtered,
        x="Match Number",
        y="Cumulative Points",
        color="Team",
        markers=True,
        title="Cumulative Points Progression"
    )

    st.plotly_chart(fig, use_container_width=True)

    # Cumulative goals chart

    fig = px.line(
        filtered,
        x="Match Number",
        y="Cumulative Goals",
        color="Team",
        markers=True,
        title="Cumulative Goals Progression"
    )

    st.plotly_chart(fig, use_container_width=True)

    # Individual team historical analysis

    st.subheader("Individual Match Performance")

    selected = st.selectbox(
        "Select team for historical analysis",
        sorted(history["Team"].unique()),
        key="historical_team"
    )

    team_history = history[
        history["Team"] == selected
    ]

    fig = px.bar(
        team_history,
        x="Opponent",
        y=["Goals For", "Goals Against"],
        barmode="group",
        title=f"{selected}: Goals Scored vs Conceded",
        color_discrete_sequence=["#36B37E", "#FF5630"]
    )

    st.plotly_chart(fig, use_container_width=True)

    # Home versus away analysis

    st.subheader("Home vs Away Performance")

    summary = team_history.groupby("Venue").agg(
        Matches=("Points", "count"),
        Wins=("Points", lambda x: (x == 3).sum()),
        Goals_Scored=("Goals For", "sum"),
        Goals_Conceded=("Goals Against", "sum"),
        Total_Points=("Points", "sum")
    ).reset_index()

    summary["Win Rate (%)"] = (
        summary["Wins"] / summary["Matches"] * 100
    ).round(2)

    summary["Points Per Match"] = (
        summary["Total_Points"] / summary["Matches"]
    ).round(2)

    st.dataframe(
        summary,
        hide_index=True,
        use_container_width=True
    )

    st.subheader("Historical Match Records")

    st.dataframe(
        team_history[[
            "Match Number",
            "Opponent",
            "Venue",
            "Goals For",
            "Goals Against",
            "Points",
            "Cumulative Points"
        ]],
        hide_index=True,
        use_container_width=True
    )

    st.caption(
        "Historical analytics calculated from collected "
        "match records. Points calculations apply to "
        "league-phase matches."
    )


historical_dashboard()

from comparison import get_comparison_data


@st.fragment(run_every="300s")
def team_comparison_dashboard():

    st.divider()
    st.header("⚔️ Advanced Team Comparison")

    st.caption(
        "Compare attacking, defensive and overall performance "
        "across Champions League teams."
    )

    try:
        df = get_comparison_data()
    except Exception:
        st.warning("Team comparison data unavailable.")
        return

    teams = df["Team"].tolist()

    if len(teams) < 2:
        st.warning("Not enough teams available.")
        return

    c1, c2 = st.columns(2)

    with c1:
        team_a = st.selectbox(
            "Select first team",
            teams,
            index=0,
            key="comparison_team_a"
        )

    with c2:
        team_b = st.selectbox(
            "Select second team",
            teams,
            index=1,
            key="comparison_team_b"
        )

    if team_a == team_b:
        st.info("Please select two different teams.")
        return

    a = df[df["Team"] == team_a].iloc[0]
    b = df[df["Team"] == team_b].iloc[0]

    c1, c2 = st.columns(2)

    with c1:
        st.subheader(team_a)
        st.metric("League Position", int(a["Position"]))
        st.metric("Points", int(a["Points"]))
        st.metric("Win Percentage", f'{a["Win Percentage"]}%')

    with c2:
        st.subheader(team_b)
        st.metric("League Position", int(b["Position"]))
        st.metric("Points", int(b["Points"]))
        st.metric("Win Percentage", f'{b["Win Percentage"]}%')

    metrics = [
        "Played",
        "Wins",
        "Draws",
        "Losses",
        "Goals For",
        "Goals Against",
        "Goal Difference",
        "Goals Per Game",
        "Conceded Per Game",
        "Points Per Game",
        "Points Efficiency"
    ]

    comparison_table = pd.DataFrame({
        "Metric": metrics,
        team_a: [a[m] for m in metrics],
        team_b: [b[m] for m in metrics]
    })

    st.subheader("📋 Side-by-Side Statistics")

    st.dataframe(
        comparison_table,
        hide_index=True,
        use_container_width=True
    )


    st.subheader("📊 Team Performance Radar")

    radar_metrics = {
        "Goals Per Game Score": "Attack",
        "Conceded Per Game Score": "Defense",
        "Win Percentage Score": "Win Rate",
        "Points Per Game Score": "Points Rate",
        "Points Efficiency Score": "Efficiency",
        "Goal Difference Score": "Goal Difference"
    }

    radar_data = []

    for team in [team_a, team_b]:
        row = df[df["Team"] == team].iloc[0]

        for metric, label in radar_metrics.items():
            radar_data.append({
                "Team": team,
                "Metric": label,
                "Score": row[metric]
            })

    radar_df = pd.DataFrame(radar_data)

    fig = px.line_polar(
        radar_df,
        r="Score",
        theta="Metric",
        color="Team",
        line_close=True,
        range_r=[0, 100],
        color_discrete_sequence=["#2563EB", "#F97316"],
        title="Relative Team Performance"
    )

    fig.data[0].update(
        fill="toself",
        fillcolor="rgba(37, 99, 235, 0.15)",
        line=dict(width=3, dash="solid")
    )

    fig.data[1].update(
        fill="toself",
        fillcolor="rgba(249, 115, 22, 0.15)",
        line=dict(width=3, dash="dash")
    )  
    fig.update_layout(height=500)

    st.plotly_chart(fig, width="stretch")

    st.caption(
        "Scores represent league-wide percentile rankings. "
        "Higher scores indicate stronger relative performance."
    )


team_comparison_dashboard()
