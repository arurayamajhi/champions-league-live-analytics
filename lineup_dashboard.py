import sqlite3
import json

import pandas as pd
import streamlit as st

from lineup_pitch import create_pitch
from player_dashboard import load_players

DB = "player_analytics.db"

@st.cache_data(ttl=300)
def load_historical_matches():

    with sqlite3.connect(DB) as conn:

        return pd.read_sql_query("""
            SELECT *
            FROM sportscore_match_details
            ORDER BY kickoff DESC
        """, conn)

@st.cache_data(ttl=300)
def load_identity_mapping():

    with sqlite3.connect(DB) as conn:

        return pd.read_sql_query("""
            SELECT *
            FROM historical_player_candidates
        """, conn)

def enrich_players(records, team_slug):

    profiles = load_players()
    mapping = load_identity_mapping()

    results = []

    for original in records:

        player = dict(original)

        player["mapping_status"] = "Unlinked"
        player["local_portrait"] = None

        candidate = mapping[
            mapping["Historical Slug"].eq(
                player.get("slug")
            )
            & mapping["Team Slug"].eq(team_slug)
        ]

        if len(candidate) == 1:

            identity = candidate.iloc[0]

            profile = profiles[
                profiles["Player Slug"].eq(
                    identity["Database Slug"]
                )
                & profiles["Team Slug"].eq(team_slug)
            ]

            if len(profile) == 1:

                profile = profile.iloc[0]

                player["mapping_status"] = (
                    identity["Match Status"]
                )

                player["profile_slug"] = (
                    profile["Player Slug"]
                )

                player["local_portrait"] = (
                    profile.get("Local Portrait")
                )

                player["profile_name"] = (
                    profile.get("Player")
                )

        results.append(player)

    return results

def player_table(records):

    positions = {
        "G": "Goalkeeper",
        "D": "Defender",
        "M": "Midfielder",
        "F": "Forward"
    }

    rows = []

    for player in records:

        rows.append({
            "No.": player.get("number"),
            "Player": player.get("name"),
            "Position": positions.get(
                player.get("position"),
                player.get("position")
            ),
            "Captain": (
                "Yes" if player.get("captain") else ""
            ),
            "Profile": player.get(
                "mapping_status", "Unlinked"
            )
        })

    return pd.DataFrame(rows)

def render_team(match, side, portraits):

    lineups = match.get("lineups") or {}

    team = match.get(side, "")
    slug = match.get(side + "_slug", "")

    formation = lineups.get(
        side + "_formation"
    )

    starters = enrich_players(
        lineups.get(side + "_xi") or [],
        slug
    )

    substitutes = enrich_players(
        lineups.get(side + "_subs") or [],
        slug
    )

    st.subheader(team)

    st.caption(
        f"Formation: {formation or 'Unavailable'}"
    )

    fig = create_pitch(
        starters,
        formation,
        slug,
        team,
        show_portraits=portraits
    )

    if fig is not None:

        st.plotly_chart(
            fig,
            use_container_width=True,
            key=f"history_pitch_{match['id']}_{side}",
            config={"displayModeBar": False}
        )

    else:

        st.info(
            "Complete pitch information is unavailable."
        )

    st.markdown(
        f"**Starting XI ({len(starters)})**"
    )

    if starters:

        st.dataframe(
            player_table(starters),
            hide_index=True,
            use_container_width=True
        )

    else:
        st.caption("Starting lineup unavailable.")

    with st.expander(
        f"Substitutes ({len(substitutes)})"
    ):

        if substitutes:

            st.dataframe(
                player_table(substitutes),
                hide_index=True,
                use_container_width=True
            )

        else:
            st.caption("Substitute data unavailable.")

def render_timeline(match):

    st.subheader("Match Timeline")

    incidents = match.get("incidents") or []

    if not incidents:

        st.info("Match incidents unavailable.")
        return

    rows = []

    for event in incidents:

        side = event.get("side")

        team = (
            match.get(side, side)
            if side in ["home", "away"]
            else ""
        )

        event_type = event.get("type", "Event")

        description = event.get("player") or ""

        if event.get("is_goal"):
            event_type = "⚽ " + event_type

        elif event.get("is_sub"):

            event_type = "🔄 Substitution"

            description = (
                f'IN: {event.get("player_in", "Unknown")}'
                f' | OUT: {event.get("player_out", "Unknown")}'
            )

        elif "yellow" in event_type.lower():
            event_type = "🟨 " + event_type

        elif "red" in event_type.lower():
            event_type = "🟥 " + event_type

        score = ""

        if (
            event.get("home_score") is not None
            and event.get("away_score") is not None
        ):

            score = (
                f'{event["home_score"]}'
                f'–{event["away_score"]}'
            )

        rows.append({
            "Minute": event.get("time"),
            "Team": team,
            "Event": event_type,
            "Details": description,
            "Score": score
        })

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        use_container_width=True
    )

def render_historical_lineups():

    st.header("Historical Match Lineups")

    st.caption(
        "Starting lineups, formations, substitutes "
        "and match events supplied by SportScore."
    )

    try:

        matches = load_historical_matches()

    except Exception:

        st.info(
            "Historical lineup data is not yet available."
        )
        return

    if matches.empty:

        st.info("No historical matches collected yet.")
        return

    complete = (
        matches["confirmed"].eq(1)
        & matches["home_starters"].eq(11)
        & matches["away_starters"].eq(11)
    )

    a, b, c, d = st.columns(4)

    a.metric("Collected Matches", len(matches))
    b.metric("Complete Lineups", int(complete.sum()))
    c.metric("Starting Players", int(
        matches["home_starters"].sum()
        + matches["away_starters"].sum()
    ))
    d.metric("Match Events", int(
        matches["incidents"].sum()
    ))

    complete_only = st.checkbox(
        "Show complete confirmed lineups only",
        value=True
    )

    available = (
        matches[complete].copy()
        if complete_only
        else matches.copy()
    )

    clubs = sorted(
        set(available["home"])
        | set(available["away"])
    )

    club = st.selectbox(
        "Filter by club",
        ["All Clubs"] + clubs
    )

    if club != "All Clubs":

        available = available[
            available["home"].eq(club)
            | available["away"].eq(club)
        ]

    if available.empty:

        st.info("No matching historical lineups.")
        return

    labels = {}

    for _, row in available.iterrows():

        date = str(row["kickoff"])[:10]

        labels[row["match_id"]] = (
            f'{date} | {row["home"]} vs {row["away"]}'
        )

    selected = st.selectbox(
        "Select historical match",
        list(labels),
        format_func=lambda key: labels[key]
    )

    row = available[
        available["match_id"].eq(selected)
    ].iloc[0]

    match = json.loads(row["payload"])

    st.subheader(
        f'{match["home"]} '
        f'{match.get("home_score", "–")} – '
        f'{match.get("away_score", "–")} '
        f'{match["away"]}'
    )

    if match.get("venue"):
        st.caption(f'🏟️ {match["venue"]}')

    if match.get("referee"):
        st.caption(f'Referee: {match["referee"]}')

    if (
        row["confirmed"] == 1
        and row["home_starters"] == 11
        and row["away_starters"] == 11
    ):

        st.success(
            "Complete provider-confirmed starting lineups"
        )

    else:

        st.warning(
            "Incomplete or unconfirmed lineup information"
        )

    portraits = st.toggle(
        "Show player portraits",
        value=True
    )

    st.caption(
        "Formations are provider-reported. "
        "Individual pitch placements are estimated."
    )

    home_column, away_column = st.columns(2)

    with home_column:
        render_team(match, "home", portraits)

    with away_column:
        render_team(match, "away", portraits)

    st.divider()

    render_timeline(match)

    with st.expander("Data Sources and Limitations"):

        st.markdown(
            "Match lineups and events: "
            "[SportScore](https://sportscore.com/)."
        )

        st.write(
            "Player profile links use provisional "
            "identity mappings. Unmatched players "
            "retain their original match names "
            "and shirt numbers."
        )

        st.write(
            "Exact tactical positions and injury "
            "information are not independently verified."
        )

        st.caption(
            f'Collected: {row["collected_at"]}'
        )
