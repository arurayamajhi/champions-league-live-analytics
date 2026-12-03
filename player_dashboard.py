import sqlite3
import pandas as pd
import streamlit as st
import plotly.express as px
from pathlib import Path
from html import escape
from urllib.parse import urlparse


DB = "player_analytics.db"


@st.cache_data(ttl=300)
def load_players():
    if not Path(DB).exists():
        return pd.DataFrame()

    with sqlite3.connect(DB) as conn:
        return pd.read_sql_query(
            "SELECT * FROM unified_rosters",
            conn
        )


def clean_value(value, suffix=""):
    if pd.isna(value) or str(value).strip() == "":
        return "Unavailable"

    if isinstance(value, float) and value.is_integer():
        value = int(value)

    return str(value) + suffix


def player_headshot(url, name, size=90):
    return f"""
    <div role="img" aria-label="Headshot unavailable"
         style="position:relative;
                width:{size}px;height:{size}px;
                max-width:100%;
                flex-shrink:0;
                background:#080F35;
                border:1px solid #28386D;
                border-radius:14px;
                overflow:hidden;">
        <div style="position:absolute;
                    top:15%;left:33%;
                    width:34%;height:34%;
                    border-radius:50%;
                    background:#7583AD;">
        </div>
        <div style="position:absolute;
                    bottom:0;left:15%;
                    width:70%;height:43%;
                    border-radius:50% 50% 0 0;
                    background:#7583AD;">
        </div>
    </div>
    """


def player_card(player):
    name = escape(clean_value(player["Player"]))
    team = escape(clean_value(player["Team"]))
    position = escape(clean_value(player["Position"]))
    country = escape(clean_value(player["Nationality"]))
    age = escape(clean_value(player["Age"]))
    source = escape(clean_value(player["Source"]))

    photo = player_headshot(
        player["Player Image"],
        player["Player"],
        90
    )

    st.html(f"""
    <div style="display:flex;
                flex-wrap:wrap;
                align-items:center;
                justify-content:center;
                gap:14px;
                padding:16px;
                background:linear-gradient(
                    145deg,#101C50,#0B143D
                );
                border:1px solid #28386D;
                border-radius:14px;
                min-height:155px;
                box-sizing:border-box;
                margin-bottom:8px;">

        {photo}

        <div style="flex:1 1 140px;
                    min-width:0;
                    overflow-wrap:anywhere;">

            <div style="font-size:17px;
                        font-weight:700;
                        line-height:1.3;
                        color:#FFFFFF;">
                {name}
            </div>

            <div style="color:#849FFF;
                        font-size:13px;
                        font-weight:600;
                        margin-top:5px;">
                {position}
            </div>

            <div style="color:#C5CDDE;
                        font-size:12px;
                        margin-top:5px;">
                {team}
            </div>

            <div style="color:#C5CDDE;
                        font-size:12px;
                        margin-top:4px;">
                {country} | Age: {age}
            </div>

            <div style="color:#849FFF;
                        font-size:10px;
                        margin-top:8px;">
                {source} · Provisional
            </div>

        </div>
    </div>
    """)


def player_dashboard(get_team_logo=None):

    st.header("Player Analytics")

    df = load_players()

    if df.empty:
        st.warning("Player roster data is unavailable.")
        return

    st.caption(
        "2026–27 provisional roster data. "
        "Official UEFA squad registration and current "
        "club assignments require verification."
    )

    st.markdown(
        "Football data provided by "
        "[Football-Data.org](https://www.football-data.org/) "
        "| Supplementary data: "
        "[SportScore](https://sportscore.com/)"
    )

    st.caption(
        "Season-specific headshots pending verification."
    )

    df["Position"] = df["Position"].fillna("Unknown")

    image_count = df["Player Image"].fillna(
        ""
    ).str.startswith("https://").sum()

    a, b, c = st.columns(3)

    a.metric("Player Records", len(df))
    b.metric("Clubs Represented", df["Team"].nunique())
    c.metric("Headshot URLs", int(image_count))

    squads, profiles, demographics = st.tabs([
        "Club Squads",
        "Player Profiles",
        "Squad Analytics"
    ])

    with squads:

        teams = sorted(df["Team"].dropna().unique())

        team = st.selectbox(
            "Select Club",
            teams,
            index=teams.index("FC Barcelona")
            if "FC Barcelona" in teams else 0,
            key="player_squad_team"
        )

        if get_team_logo:
            logo = get_team_logo(team)
            if logo:
                st.image(logo, width=65)

        squad = df[df["Team"] == team].copy()

        st.subheader(team)

        if team == "Slovan Bratislava":
            st.warning(
                "Supplementary SportScore roster. "
                "Current-season accuracy is unverified."
            )

        st.caption(f"{len(squad)} player records")

        col1, col2 = st.columns(2)

        position = col1.selectbox(
            "Position",
            ["All Positions"] +
            sorted(squad["Position"].unique())
        )

        search = col2.text_input("Search player")

        if position != "All Positions":
            squad = squad[
                squad["Position"] == position
            ]

        if search:
            squad = squad[
                squad["Player"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        view = st.radio(
            "Display",
            ["Cards", "Table"],
            horizontal=True,
            key="player_roster_view"
        )

        st.caption(f"{len(squad)} matching records")

        if view == "Cards":
            columns = st.columns(2)

            for i, (_, player) in enumerate(
                squad.iterrows()
            ):
                with columns[i % 2]:
                    player_card(player)

        else:
            st.dataframe(
                squad[[
                    "Player Image", "Player",
                    "Position", "Age",
                    "Nationality", "Height CM"
                ]],
                column_config={
                    "Player Image":
                        st.column_config.ImageColumn(
                            "Headshot", width="small"
                        )
                },
                hide_index=True,
                width="stretch"
            )

        st.download_button(
            "Download filtered squad CSV",
            squad.drop(
                columns=["Player Image", "Country Logo"]
            ).to_csv(index=False),
            file_name="club_squad.csv",
            mime="text/csv"
        )

    with profiles:

        options = {
            f'{r["Player"]} — {r["Team"]} '
            f'({r["Player Slug"]})': i
            for i, r in df.iterrows()
        }

        selected = st.selectbox(
            "Select Player",
            sorted(options),
            key="individual_player_profile"
        )

        player = df.loc[options[selected]]

        player_card(player)

        st.caption(
            "Match performance statistics will appear "
            "after the match-statistics integration."
        )

        st.caption(
            "Roster retrieved: "
            + clean_value(player["Collected At"])
        )

    with demographics:

        team = st.selectbox(
            "Club for analysis",
            ["All Clubs"] +
            sorted(df["Team"].dropna().unique()),
            key="player_demographics_team"
        )

        subset = df if team == "All Clubs" else df[
            df["Team"] == team
        ]

        ages = pd.to_numeric(
            subset["Age"], errors="coerce"
        )

        heights = pd.to_numeric(
            subset["Height CM"], errors="coerce"
        )

        a, b, c = st.columns(3)

        a.metric("Player Records", len(subset))
        b.metric(
            "Average Known Age",
            f"{ages.mean():.1f}"
            if ages.notna().any() else "N/A"
        )
        c.metric(
            "Average Known Height",
            f"{heights.mean():.1f} cm"
            if heights.notna().any() else "N/A"
        )

        positions = subset["Position"].value_counts(
        ).rename_axis("Position").reset_index(
            name="Players"
        )

        fig = px.bar(
            positions,
            x="Position",
            y="Players",
            title="Position Distribution",
            color_discrete_sequence=["#3264FF"]
        )

        st.plotly_chart(fig, width="stretch")

        if ages.notna().any():
            fig = px.histogram(
                subset,
                x="Age",
                nbins=15,
                title="Age Distribution",
                color_discrete_sequence=["#7952FF"]
            )

            st.plotly_chart(fig, width="stretch")

        st.caption(
            f"Known ages: {ages.notna().sum()}/{len(subset)}"
            f" | Known heights: "
            f"{heights.notna().sum()}/{len(subset)}"
        )
