
import streamlit as st
import pandas as pd
import requests
import plotly.express as px
import sqlite3

from datetime import datetime
from zoneinfo import ZoneInfo


@st.cache_data(ttl=300)
def get_club_logo_map():
    """Load club crest URLs for all 36 teams."""
    try:
        with sqlite3.connect("club_metadata.db") as conn:
            logos = pd.read_sql_query(
                "SELECT team AS Team, logo AS [Club Logo] FROM clubs",
                conn
            )

        return dict(zip(logos["Team"], logos["Club Logo"]))

    except Exception:
        return {}


def get_team_logo(team):
    return get_club_logo_map().get(team, "")


def show_team_identity(team, width=42):
    """Display a club crest beside its team name."""
    logo = get_team_logo(team)

    image_col, name_col = st.columns(
        [1, 5],
        vertical_alignment="center"
    )

    with image_col:
        if logo:
            st.image(logo, width=width)

    with name_col:
        st.write(f"**{team}**")


def show_match_identity(
    home,
    away,
    home_score=None,
    away_score=None,
    status=None,
    kickoff=None
):
    """Display a professional match card."""

    from html import escape

    home_logo = get_team_logo(home)
    away_logo = get_team_logo(away)

    def crest(url, name):
        if not isinstance(url, str):
            return ""
        if not url.startswith("https://"):
            return ""
        return (
            f'<img src="{escape(url, quote=True)}" '
            f'alt="{escape(str(name), quote=True)} crest" '
            'style="width:64px;height:64px;'
            'object-fit:contain;">'
        )

    has_score = (
        home_score is not None
        and away_score is not None
        and pd.notna(home_score)
        and pd.notna(away_score)
    )

    if has_score:
        score = f"{home_score} – {away_score}"
    else:
        score = "VS"

    status_label = str(status or "MATCH CENTER")

    if "live" in status_label.lower():
        status_color = "#4ADE80"
    elif "upcoming" in status_label.lower():
        status_color = "#849FFF"
    else:
        status_color = "#C5CDDE"

    kickoff_label = escape(str(kickoff or ""))

    st.markdown(
        f"""
        <div style="
            background:linear-gradient(
                145deg,#101C50,#0B143D
            );
            border:1px solid #293D85;
            border-radius:16px;
            padding:20px 12px;
            margin-bottom:16px;">

            <div style="
                display:flex;
                justify-content:space-between;
                flex-wrap:wrap;
                gap:8px;
                font-size:10px;
                letter-spacing:1px;
                margin-bottom:20px;">

                <span style="color:#C5CDDE;">
                    CHAMPIONS LEAGUE
                </span>

                <span style="color:{status_color};">
                    {escape(status_label.upper())}
                </span>
            </div>

            <div style="
                display:grid;
                grid-template-columns:
                    minmax(0,1fr) minmax(65px,0.8fr) minmax(0,1fr);
                align-items:center;
                gap:8px;
                text-align:center;">

                <div>
                    {crest(home_logo, home)}
                    <div style="
                        margin-top:8px;
                        font-weight:600;
                        color:#FFFFFF;
                        overflow-wrap:anywhere;">
                        {escape(str(home))}
                    </div>
                </div>

                <div>
                    <div style="
                        font-size:clamp(20px,3vw,36px);
                        font-weight:700;
                        color:#FFFFFF;">
                        {escape(score)}
                    </div>
                    <div style="
                        font-size:12px;
                        color:#C5CDDE;">
                        {kickoff_label}
                    </div>
                </div>

                <div>
                    {crest(away_logo, away)}
                    <div style="
                        margin-top:8px;
                        font-weight:600;
                        color:#FFFFFF;
                        overflow-wrap:anywhere;">
                        {escape(str(away))}
                    </div>
                </div>

            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


st.set_page_config(
    page_title="Champions League Analytics",
    page_icon="⚽",
    layout="wide"
)

# Global professional KPI card styling
st.markdown("""
<style>

[data-testid="stMetric"] {
    background: linear-gradient(
        145deg, #101C50, #0B143D
    );
    border: 1px solid #293D85;
    border-bottom: 3px solid #3264FF;
    border-radius: 14px;
    padding: 20px 16px;
    min-height: 115px;
    box-shadow: 0 4px 15px rgba(0,0,0,0.20);
    transition: border-color 0.2s ease;
}

[data-testid="stMetric"]:hover {
    border-color: #7952FF;
}

[data-testid="stMetricLabel"] {
    color: #C5CDDE !important;
}

[data-testid="stMetricLabel"] p {
    font-size: 12px !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    white-space: normal !important;
}

[data-testid="stMetricValue"] {
    color: #FFFFFF !important;
    font-size: clamp(22px, 3vw, 34px) !important;
    font-weight: 700 !important;
}



/* Global dashboard typography and spacing */

[data-testid="stMainBlockContainer"] {
    max-width: 1600px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

h1 {
    font-size: clamp(26px, 4vw, 42px) !important;
    font-weight: 800 !important;
    letter-spacing: -0.8px;
}

h2 {
    font-size: clamp(22px, 3vw, 30px) !important;
    font-weight: 700 !important;
    letter-spacing: -0.4px;
}

h3 {
    font-size: clamp(17px, 2vw, 22px) !important;
    font-weight: 600 !important;
}

[data-testid="stCaptionContainer"] {
    color: #AAB8D6 !important;
}

[data-testid="stSidebar"] {
    border-right: 1px solid #293D85;
}

[data-testid="stDataFrame"] {
    border: 1px solid #293D85;
    border-radius: 10px;
    overflow: hidden;
}

[data-baseweb="tab-list"] {
    gap: 12px;
}

[data-baseweb="tab"] {
    font-weight: 600;
}

hr {
    border-color: #293D85 !important;
}

@media (max-width: 768px) {

    [data-testid="stMainBlockContainer"] {
        padding-left: 1rem;
        padding-right: 1rem;
        padding-top: 1rem;
    }

    [data-testid="stMetric"] {
        padding: 12px;
        min-height: 90px;
    }

    [data-testid="stMetricValue"] {
        font-size: 24px !important;
    }

    [data-baseweb="tab-list"] {
        gap: 4px;
        overflow-x: auto;
    }

}

</style>
""", unsafe_allow_html=True)



with st.sidebar:
    st.title("Champions League")
    st.caption("2026–27 Season")
    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Overview & Standings",
            "Live Match Center",
            "Historical Analytics",
            "Team Comparison",
            "Data Pipeline Monitor"
        ]
    )

    st.divider()
    st.caption("Champions League Performance Intelligence")
    st.caption("Independent Analytics Project")


logo_col, title_col = st.columns([1, 9], vertical_alignment="center")

with logo_col:
    st.image("assets/ucl_logo.png", width=90)

with title_col:
    st.title("UEFA Champions League Analytics")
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

    metadata = pd.DataFrame(data["tables"][0]["rows"])

    df["Club Logo"] = metadata["team_logo"].fillna("")
    df["Team Slug"] = metadata["team_slug"].fillna("")
    df["Form"] = metadata["form"].fillna("")
    df["Qualification Zone"] = df["Position"].apply(
        lambda pos: "Round of 16" if pos <= 8
        else "Playoff" if pos <= 24
        else "Elimination"
    )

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

    trophy_col, heading_col = st.columns([1, 15], vertical_alignment="center")

    with trophy_col:
        st.image("assets/ucl_trophy.png", width=45)

    with heading_col:
        st.header("League Standings")

    standings_display = df.sort_values("Position").copy()

    standings_display["Club Logo"] = (
        standings_display["Team"].map(get_team_logo)
    )

    standings_display["Qualification Zone"] = (
        standings_display["Position"].apply(
            lambda pos: "Round of 16" if pos <= 8
            else "Playoffs" if pos <= 24
            else "Elimination"
        )
    )

    form_map = {}

    try:
        with sqlite3.connect("champions_league.db") as conn:
            results = pd.read_sql_query(
                """
                SELECT home, away, home_score, away_score, time
                FROM matches
                WHERE status = 'finished'
                AND home_score IS NOT NULL
                AND away_score IS NOT NULL
                """,
                conn
            )

        results["time"] = pd.to_datetime(
            results["time"], utc=True, errors="coerce"
        )

        results = results.dropna(subset=["time"])
        results = results.sort_values("time")

        for _, match in results.iterrows():
            home = match["home"]
            away = match["away"]

            if int(match["home_score"]) > int(match["away_score"]):
                home_result, away_result = "W", "L"
            elif int(match["home_score"]) < int(match["away_score"]):
                home_result, away_result = "L", "W"
            else:
                home_result, away_result = "D", "D"

            form_map.setdefault(home, []).append(home_result)
            form_map.setdefault(away, []).append(away_result)

    except Exception:
        st.caption("Recent form data temporarily unavailable.")

    symbols = {
        "W": "🟢 W",
        "D": "⚪ D",
        "L": "🔴 L"
    }

    standings_display["Form"] = standings_display["Team"].apply(
        lambda team: "  ".join(
            symbols[result]
            for result in form_map.get(team, [])[-5:]
        ) or "Unavailable"
    )

    def zone_style(value):
        colors = {
            "Round of 16": "#849FFF",
            "Playoffs": "#B5A0FF",
            "Elimination": "#AAB8D6"
        }

        return (
            f"color: {colors.get(value, '#FFFFFF')};"
            "font-weight: bold;"
        )

    st.caption(
        "🔵 Top 8: Round of 16  |  "
        "🟣 9–24: Playoffs  |  "
        "⚪ 25–36: Elimination"
    )

    styled_standings = standings_display.style.map(
        zone_style,
        subset=["Qualification Zone"]
    )

    st.dataframe(
        styled_standings,
        column_order=[
            "Position", "Club Logo", "Team",
            "Played", "Wins", "Draws", "Losses",
            "Goals For", "Goals Against",
            "Goal Difference", "Points",
            "Qualification Zone", "Form"
        ],
        column_config={
            "Club Logo": st.column_config.ImageColumn(
                "Club", width="small"
            ),
            "Position": st.column_config.NumberColumn(
                "Rank", width="small"
            ),
            "Qualification Zone": st.column_config.TextColumn(
                "Current Zone", width="medium"
            ),
            "Form": st.column_config.TextColumn(
                "Recent Form", width="large"
            )
        },
        hide_index=True,
        width="stretch",
        height=600
    )

    st.caption(
        "Qualification zones are provisional. "
        "Form uses up to five stored completed matches, "
        "ordered oldest to newest. "
        "W = Win, D = Draw, L = Loss."
    )

    st.header("📊 Team Performance Analytics")

    def club_ranking(data, metric, title, color):

        st.subheader(title)

        maximum = max(float(data[metric].max()), 1)

        for _, club in data.iterrows():

            name = club["Team"]
            value = int(club[metric])
            logo = club.get("Club Logo", "") or get_team_logo(name)

            image_col, name_col, value_col = st.columns(
                [1, 7, 2],
                vertical_alignment="center"
            )

            with image_col:
                if logo:
                    st.image(logo, width=32)

            with name_col:
                st.markdown(f"**{name}**")

            with value_col:
                st.markdown(f"**{value}**")

            percentage = value / maximum * 100

            st.markdown(
                f"""
                <div style="
                    background-color:#101C50;
                    border-radius:6px;
                    height:12px;
                    margin-bottom:12px;
                    overflow:hidden;">
                    <div style="
                        width:{percentage}%;
                        height:100%;
                        background-color:{color};
                        border-radius:6px;">
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

    c1, c2 = st.columns(2)

    with c1:
        attack = df.nlargest(10, "Goals For")

        club_ranking(
            attack,
            "Goals For",
            "Top 10 Attacking Teams",
            "#3264FF"
        )

    with c2:
        defense = df.nsmallest(10, "Goals Against")

        club_ranking(
            defense,
            "Goals Against",
            "Top 10 Defensive Teams",
            "#7952FF"
        )

        st.caption("Fewer goals conceded indicates better defense.")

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

    show_team_identity(selected_team)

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


if page == "Overview & Standings":
    dashboard()




from database_guard import ensure_match_database


def check_match_database():
    try:
        status = ensure_match_database()

        if status == "restored":
            st.warning(
                "Match data restored from local backup. "
                "Some records may be outdated."
            )

        elif status == "unavailable":
            st.warning("Match database temporarily unavailable.")
            return False

        return True

    except Exception as e:
        st.warning(f"Database recovery unavailable: {e}")
        return False


@st.fragment(run_every="60s")
def match_center():

    st.divider()
    st.header("⚽ Champions League Match Center")

    if not check_match_database():
        return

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
        show_team_identity(selected)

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

                minute = match.get("live_minute")

                match_clock = (
                    f"{minute}'"
                    if minute is not None and minute != ""
                    else ""
                )

                match_status = (
                    match.get("status_text") or "Live"
                )

                show_match_identity(
                    match["home"],
                    match["away"],
                    match.get("home_score"),
                    match.get("away_score"),
                    status=f"Live | {match_status}",
                    kickoff=match_clock
                )

        except Exception as e:
            st.warning(f"Live feed unavailable: {e}")

    with tab2:

        fixtures = matches[
            matches["status"] == "upcoming"
        ].sort_values("Kickoff")

        fixture_view = st.radio(
            "Display upcoming fixtures",
            ["Cards", "Table"],
            horizontal=True,
            key="fixture_view"
        )

        st.caption(
            f"{len(fixtures)} upcoming fixtures collected"
        )

        if fixtures.empty:
            st.info("No upcoming fixtures available.")

        elif fixture_view == "Cards":

            fixture_limit = st.selectbox(
                "Fixtures to display",
                [5, 10, 20, "All"],
                index=1,
                key="fixture_limit"
            )

            visible_fixtures = (
                fixtures if fixture_limit == "All"
                else fixtures.head(fixture_limit)
            )

            for _, match in visible_fixtures.iterrows():

                show_match_identity(
                    match["home"],
                    match["away"],
                    status="Upcoming",
                    kickoff=(
                        f'{match["Date"]} | '
                        f'{match["Kickoff Time"]} CT'
                    )
                )

        else:
            fixtures_display = fixtures[[
                "Date", "Kickoff Time", "home", "away", "status_text"
            ]].copy()

            fixtures_display["Home Crest"] = fixtures_display["home"].map(get_team_logo)
            fixtures_display["Away Crest"] = fixtures_display["away"].map(get_team_logo)

            fixtures_display = fixtures_display.rename(columns={
                "home": "Home Team",
                "away": "Away Team",
                "status_text": "Status"
            })

            st.dataframe(
                fixtures_display,
                column_config={
                    "Home Crest": st.column_config.ImageColumn("Home", width="small"),
                    "Away Crest": st.column_config.ImageColumn("Away", width="small")
                },
                column_order=[
                    "Date", "Kickoff Time", "Home Crest",
                    "Home Team", "Away Crest", "Away Team", "Status"
                ],
                hide_index=True,
                use_container_width=True
            )

    with tab3:

        results = matches[
            matches["status"] == "finished"
        ].sort_values("Kickoff", ascending=False)

        results_view = st.radio(
            "Display completed matches",
            ["Cards", "Table"],
            horizontal=True,
            key="results_view"
        )

        st.caption(
            f"{len(results)} completed matches collected"
        )

        if results.empty:
            st.info("No completed matches available.")

        elif results_view == "Cards":

            results_limit = st.selectbox(
                "Results to display",
                [5, 10, 20, "All"],
                index=1,
                key="results_limit"
            )

            visible_results = (
                results if results_limit == "All"
                else results.head(results_limit)
            )

            for _, match in visible_results.iterrows():

                home_score = (
                    int(match["home_score"])
                    if pd.notna(match["home_score"])
                    else None
                )

                away_score = (
                    int(match["away_score"])
                    if pd.notna(match["away_score"])
                    else None
                )

                show_match_identity(
                    match["home"],
                    match["away"],
                    home_score,
                    away_score,
                    status="Full Time",
                    kickoff=str(match["Date"])
                )

        else:
            results_display = results[[
                "Date", "home", "home_score", "away_score", "away"
            ]].copy()

            results_display["Home Crest"] = results_display["home"].map(get_team_logo)
            results_display["Away Crest"] = results_display["away"].map(get_team_logo)

            results_display = results_display.rename(columns={
                "home": "Home Team",
                "home_score": "Home Goals",
                "away_score": "Away Goals",
                "away": "Away Team"
            })

            st.dataframe(
                results_display,
                column_config={
                    "Home Crest": st.column_config.ImageColumn("Home", width="small"),
                    "Away Crest": st.column_config.ImageColumn("Away", width="small")
                },
                column_order=[
                    "Date", "Home Crest", "Home Team",
                    "Home Goals", "Away Goals",
                    "Away Crest", "Away Team"
                ],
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


if page == "Live Match Center":
    match_center()



from sync_matches import sync_matches


@st.cache_data(ttl=1800)
def automatic_sync():
    status = sync_matches()
    return status, datetime.now(
        ZoneInfo("America/Chicago")
    )


@st.fragment(run_every="60s")
def synchronization_status():

    st.divider()
    st.header("Data Pipeline Monitor")

    try:
        status, last_sync = automatic_sync()

        if status == "success":
            st.success("Match synchronization completed successfully")

        elif status == "rate_limited":
            st.warning(
                "API rate limit reached. Existing match data preserved."
            )

        elif status == "backup_failed":
            st.warning(
                "Match synchronization completed, "
                "but the database backup failed."
            )

        else:
            st.warning("Synchronization status unknown.")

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


if page == "Data Pipeline Monitor":
    synchronization_status()



from historical import get_historical_data


@st.fragment(run_every="60s")
def historical_dashboard():

    st.divider()
    st.header("📈 Historical Performance Analytics")

    if not check_match_database():
        return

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

    st.subheader("Selected Clubs")

    for team_name in selected_teams:
        show_team_identity(team_name)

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

    show_team_identity(selected)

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

    historical_display = team_history[[
        "Match Number",
        "Opponent",
        "Venue",
        "Goals For",
        "Goals Against",
        "Points",
        "Cumulative Points"
    ]].copy()

    historical_display.insert(
        2,
        "Club Crest",
        historical_display["Opponent"].map(get_team_logo)
    )

    st.dataframe(
        historical_display,
        column_config={
            "Club Crest": st.column_config.ImageColumn(
                "Club",
                width="small"
            )
        },
        column_order=[
            "Match Number",
            "Opponent",
            "Club Crest",
            "Venue",
            "Goals For",
            "Goals Against",
            "Points",
            "Cumulative Points"
        ],
        hide_index=True,
        use_container_width=True
    )

    st.caption(
        "Historical analytics calculated from collected "
        "match records. Points calculations apply to "
        "league-phase matches."
    )


if page == "Historical Analytics":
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
        show_team_identity(team_a)
        st.metric("League Position", int(a["Position"]))
        st.metric("Points", int(a["Points"]))
        st.metric("Win Percentage", f'{a["Win Percentage"]}%')

    with c2:
        show_team_identity(team_b)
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
        "Club A": [get_team_logo(team_a)] * len(metrics),
        team_a: [a[m] for m in metrics],
        "Club B": [get_team_logo(team_b)] * len(metrics),
        team_b: [b[m] for m in metrics]
    })

    st.subheader("📋 Side-by-Side Statistics")

    st.dataframe(
        comparison_table,
        column_config={
            "Club A": st.column_config.ImageColumn(
                team_a,
                width="small"
            ),
            "Club B": st.column_config.ImageColumn(
                team_b,
                width="small"
            )
        },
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
        color_discrete_sequence=["#527FFF", "#D6DFEF"],
        title="Relative Team Performance"
    )

    fig.data[0].update(
        fill="toself",
        fillcolor="rgba(82, 127, 255, 0.20)",
        line=dict(
            color="#527FFF",
            width=3,
            dash="solid"
        )
    )

    fig.data[1].update(
        fill="toself",
        fillcolor="rgba(214, 223, 239, 0.08)",
        line=dict(
            color="#D6DFEF",
            width=3,
            dash="dash"
        )
    )

    fig.update_layout(
        template="plotly_dark",
        height=520,
        paper_bgcolor="#050B30",
        plot_bgcolor="#050B30",
        font=dict(
            color="#E2E8FA",
            size=13
        ),
        polar=dict(
            bgcolor="#0B143D",
            radialaxis=dict(
                range=[0, 100],
                tickvals=[20, 40, 60, 80, 100],
                gridcolor="#303D66",
                linecolor="#303D66",
                tickfont=dict(
                    color="#AAB8D6",
                    size=10
                )
            ),
            angularaxis=dict(
                gridcolor="#303D66",
                linecolor="#303D66",
                tickfont=dict(
                    color="#E2E8FA",
                    size=12
                )
            )
        ),
        legend=dict(
            orientation="h",
            x=0.5,
            xanchor="center",
            y=-0.15,
            yanchor="top",
            title_text="",
            bgcolor="rgba(0,0,0,0)"
        ),
        margin=dict(
            l=85,
            r=85,
            t=65,
            b=95
        ),
        title=dict(
            x=0.5,
            xanchor="center"
        )
    )

    st.plotly_chart(fig, width="stretch")

    st.caption(
        "Scores represent league-wide percentile rankings. "
        "Higher scores indicate stronger relative performance."
    )


if page == "Team Comparison":
    team_comparison_dashboard()


@st.fragment(run_every="60s")
def refresh_engine():

    try:
        get_live_data()
    except Exception:
        pass

    try:
        automatic_sync()
    except Exception:
        pass


with st.sidebar:
    refresh_engine()
    st.caption("Automatic refresh enabled")
