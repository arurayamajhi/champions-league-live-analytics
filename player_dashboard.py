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

        provisional = pd.read_sql_query(
            "SELECT * FROM unified_rosters",
            conn
        )

        exists = conn.execute("""
            SELECT COUNT(*)
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'uefa_rosters'
        """).fetchone()[0]

        if not exists:
            return provisional

        official = pd.read_sql_query("""
            SELECT * FROM uefa_rosters
            WHERE Season = '2026-27'
        """, conn)

    if official.empty:
        return provisional


    with sqlite3.connect(DB) as conn:
        stats = pd.read_sql_query("""
            SELECT * FROM uefa_player_stats
            WHERE Season = '2026-27'
        """, conn)

    keys = [
        "UEFA Player ID",
        "UEFA Team ID",
        "Season"
    ]

    metrics = [
        "Minutes Played",
        "Matches Played",
        "Goals",
        "Assists",
        "Distance KM",
        "Top Speed KMH",
        "Local Portrait"
    ]

    official = official.merge(
        stats[keys + metrics],
        on=keys,
        how="left",
        suffixes=("", "_stats"),
        validate="one_to_one"
    )

    for metric in metrics:
        extra = metric + "_stats"

        if extra in official.columns:
            official[metric] = official[extra].combine_first(
                official[metric]
            )
            official = official.drop(columns=[extra])

    official["Player Image"] = official[
        "Local Portrait"
    ]

    official["Player Slug"] = official[
        "UEFA Player ID"
    ].map(lambda x: f"uefa-{int(x)}")

    official["Verification Status"] = (
        "Official UEFA snapshot"
    )

    official["Collected At"] = official["Snapshot Date"]
    official["Height CM"] = None
    official["Position Code"] = None
    official["Country Logo"] = None

    provisional = provisional[
        ~provisional["Team Slug"].isin(
            official["Team Slug"]
        )
    ]


    with sqlite3.connect(DB) as conn:
        performance = pd.read_sql_query("""
            SELECT * FROM uefa_unified_players
            WHERE Season = '2026-27'
        """, conn)

    registered_clubs = set(
        official["Team Slug"]
    )

    performance = performance[
        ~performance["Team Slug"].isin(
            registered_clubs
        )
    ].copy()

    performance["Collected At"] = (
        performance["Snapshot Date"]
    )

    for field in [
        "Age",
        "Nationality",
        "Height CM",
        "Shirt Number",
        "Position Code",
        "Country Logo",
        "Goals Conceded",
        "Clean Sheets",
        "Saves"
    ]:
        if field not in performance.columns:
            performance[field] = None

    covered_clubs = (
        registered_clubs
        | set(performance["Team Slug"])
    )

    provisional = provisional[
        ~provisional["Team Slug"].isin(
            covered_clubs
        )
    ]

    combined = pd.concat(
        [official, performance, provisional],
        ignore_index=True
    )

    assert combined["Player Slug"].is_unique



    with sqlite3.connect(DB) as conn:
        bio = pd.read_sql_query("""
            SELECT
                "Player Slug",
                "Team Slug",
                Player,
                Age,
                Nationality,
                "Height CM",
                Position,
                Source
            FROM unified_rosters
        """, conn)

    bio = bio.rename(columns={
        "Player Slug": "Provider Player Slug",
        "Player": "Supplemental Name",
        "Age": "Supplemental Age",
        "Nationality": "Supplemental Nationality",
        "Height CM": "Supplemental Height",
        "Position": "Supplemental Position",
        "Source": "Biography Source"
    })


    with sqlite3.connect(DB) as conn:
        cross = pd.read_sql_query("""
            SELECT
                "UEFA Player ID",
                "Team Slug",
                "Provider Player Slug"
            FROM uefa_cross_position_candidates
        """, conn)

    cross_map = cross.set_index(
        ["UEFA Player ID", "Team Slug"]
    )["Provider Player Slug"].to_dict()

    for idx, row in combined.iterrows():

        if pd.notna(row.get("Provider Player Slug")):
            continue

        key = (
            row.get("UEFA Player ID"),
            row.get("Team Slug")
        )

        if key in cross_map:
            combined.at[
                idx, "Provider Player Slug"
            ] = cross_map[key]

            combined.at[
                idx, "Identity Match Status"
            ] = "Cross-position candidate"

    combined["Original Display Name"] = combined["Player"]

    combined = combined.merge(
        bio,
        on=["Provider Player Slug", "Team Slug"],
        how="left",
        validate="many_to_one"
    )

    eligible = (
        combined["Identity Match Status"].isin([
            "Exact candidate",
            "Short-name candidate"
        ])
        & combined["Supplemental Name"].notna()
        & combined["Position"].eq(
            combined["Supplemental Position"]
        )
        & combined["Shirt Number"].isna()
    )


    cross_eligible = (
        combined["Identity Match Status"]
        .eq("Cross-position candidate")
        & combined["Supplemental Name"].notna()
        & combined["Shirt Number"].isna()
    )

    eligible = eligible | cross_eligible

    combined["Biography Status"] = None

    combined.loc[
        eligible, "Biography Status"
    ] = "Provisional provider match"

    longer_name = (
        combined["Supplemental Name"]
        .fillna("").str.len()
        > combined["Player"].str.len()
    )

    rename = eligible & longer_name

    combined.loc[
        rename, "Player"
    ] = combined.loc[
        rename, "Supplemental Name"
    ]

    for target, source in [
        ("Age", "Supplemental Age"),
        ("Nationality", "Supplemental Nationality"),
        ("Height CM", "Supplemental Height")
    ]:
        fill = (
            eligible
            & combined[target].isna()
            & combined[source].notna()
        )

        combined.loc[fill, target] = (
            combined.loc[fill, source]
        )

    assert combined["Player Slug"].is_unique


    with sqlite3.connect(DB) as conn:
        goalkeepers = pd.read_sql_query("""
            SELECT *
            FROM uefa_goalkeeper_stats
            WHERE Season = '2026-27'
        """, conn)

    keys = [
        "UEFA Player ID",
        "UEFA Team ID",
        "Season"
    ]

    metrics = [
        "Saves",
        "Goals Conceded",
        "Penalty Saves",
        "Clean Sheets",
        "Punches"
    ]

    combined = combined.merge(
        goalkeepers[keys + metrics],
        on=keys,
        how="left",
        suffixes=("", "_gk"),
        validate="one_to_one"
    )

    for metric in metrics:
        extra = metric + "_gk"

        if extra in combined.columns:
            combined[metric] = combined[
                extra
            ].combine_first(combined[metric])

            combined = combined.drop(
                columns=[extra]
            )

    saves = pd.to_numeric(
        combined["Saves"],
        errors="coerce"
    )

    conceded = pd.to_numeric(
        combined["Goals Conceded"],
        errors="coerce"
    )

    minutes = pd.to_numeric(
        combined["Minutes Played"],
        errors="coerce"
    )

    shots = saves + conceded

    combined["Estimated Save Percentage"] = (
        saves * 100
        / shots.where(shots > 0)
    ).round(2)

    combined["Goals Conceded per 90"] = (
        conceded * 90
        / minutes.where(minutes > 0)
    ).round(2)


    with sqlite3.connect(DB) as conn:
        additions = pd.read_sql_query("""
            SELECT r.*
            FROM unified_rosters r
            JOIN uefa_roster_addition_audit a
                ON r."Player Slug" = a."Player Slug"
                AND r."Team Slug" = a."Team Slug"
            WHERE a."Addition Status" =
                'Eligible provisional addition'
            AND r."Team Slug" != 'fc-barcelona'
        """, conn)

    assert len(additions) == 328
    assert additions["Player Slug"].is_unique

    additions["Provider Player Slug"] = (
        additions["Player Slug"]
    )

    additions["Player Slug"] = (
        "provisional-" + additions["Player Slug"]
    )

    additions["Verification Status"] = (
        "Provisional roster addition"
    )

    additions["Identity Match Status"] = (
        "Provider roster only"
    )

    additions["Biography Status"] = None

    additions["Season"] = "2026-27"

    additions["Player Image"] = None

    additions["Original Display Name"] = (
        additions["Player"]
    )

    for field in [
        "UEFA Player ID",
        "UEFA Team ID",
        "Shirt Number",
        "Matches Played",
        "Minutes Played",
        "Goals",
        "Assists",
        "Goals Conceded",
        "Clean Sheets",
        "Saves",
        "Penalty Saves",
        "Punches",
        "Distance KM",
        "Top Speed KMH",
        "Goals per 90",
        "Assists per 90",
        "Goal Contributions",
        "Estimated Save Percentage",
        "Goals Conceded per 90",
        "Snapshot Date"
    ]:
        additions[field] = None

    assert not additions["Provider Player Slug"].isin(
        combined["Provider Player Slug"].dropna()
    ).any()

    combined = pd.concat(
        [combined, additions],
        ignore_index=True,
        sort=False
    )

    assert combined["Player Slug"].is_unique


    minutes = pd.to_numeric(
        combined["Minutes Played"],
        errors="coerce"
    )

    matches = pd.to_numeric(
        combined["Matches Played"],
        errors="coerce"
    )

    goals = pd.to_numeric(
        combined["Goals"],
        errors="coerce"
    )

    assists = pd.to_numeric(
        combined["Assists"],
        errors="coerce"
    )

    distance = pd.to_numeric(
        combined["Distance KM"],
        errors="coerce"
    )

    saves = pd.to_numeric(
        combined["Saves"],
        errors="coerce"
    )

    valid_minutes = minutes.where(minutes > 0)
    valid_matches = matches.where(matches > 0)

    combined["Goals per 90"] = (
        goals * 90 / valid_minutes
    ).round(2)

    combined["Assists per 90"] = (
        assists * 90 / valid_minutes
    ).round(2)

    combined["Goal Contributions"] = (
        goals + assists
    )

    combined["Goal Contributions per 90"] = (
        (goals + assists) * 90 / valid_minutes
    ).round(2)

    combined["Minutes per Match"] = (
        minutes / valid_matches
    ).round(2)

    combined["Distance per 90"] = (
        distance * 90 / valid_minutes
    ).round(2)

    combined["Saves per 90"] = (
        saves * 90 / valid_minutes
    ).round(2)


    with sqlite3.connect(DB) as conn:
        physical = pd.read_sql_query("""
            SELECT
                "Player Slug",
                "Team Slug",
                "API Ninjas Player ID",
                "Club Shirt Number",
                "Height CM",
                "Weight KG",
                "Date of Birth",
                "Nationality",
                "Roster Status",
                "Collected At"
            FROM api_ninjas_player_candidates
        """, conn)

    physical = physical.rename(columns={
        "Height CM": "API Height CM",
        "Nationality": "API Nationality",
        "Collected At": "API Biography Collected At"
    })

    combined = combined.merge(
        physical,
        on=["Player Slug", "Team Slug"],
        how="left",
        validate="one_to_one"
    )

    combined["Physical Biography Source"] = None

    matched = combined[
        "API Ninjas Player ID"
    ].notna()

    combined.loc[
        matched,
        "Physical Biography Source"
    ] = "API Ninjas - provisional identity match"

    combined["Height CM"] = pd.to_numeric(
        combined["Height CM"],
        errors="coerce"
    )

    combined["Height CM"] = combined[
        "Height CM"
    ].combine_first(
        combined["API Height CM"]
    )

    combined["Nationality"] = combined[
        "Nationality"
    ].combine_first(
        combined["API Nationality"]
    )

    combined["UEFA Shirt Number"] = combined[
        "Shirt Number"
    ]

    combined["Display Shirt Number"] = pd.to_numeric(
        combined["UEFA Shirt Number"],
        errors="coerce"
    ).combine_first(
        combined["Club Shirt Number"]
    )

    combined["Shirt Number Source"] = None

    combined.loc[
        combined["Club Shirt Number"].notna(),
        "Shirt Number Source"
    ] = "API Ninjas club roster"

    combined.loc[
        combined["UEFA Shirt Number"].notna(),
        "Shirt Number Source"
    ] = "UEFA"

    assert combined["Player Slug"].is_unique

    position_order = {
        "Goalkeeper": 0,
        "Defender": 1,
        "Midfielder": 2,
        "Forward": 3
    }

    combined["_position_order"] = (
        combined["Position"]
        .map(position_order)
        .fillna(4)
    )

    combined["_shirt_order"] = pd.to_numeric(
        combined["Shirt Number"],
        errors="coerce"
    ).fillna(999)

    combined["_name_order"] = (
        combined["Player"]
        .astype(str)
        .str.casefold()
    )

    combined = combined.sort_values([
        "Team",
        "_position_order",
        "_shirt_order",
        "_name_order"
    ]).drop(columns=[
        "_position_order",
        "_shirt_order",
        "_name_order"
    ]).reset_index(drop=True)

    return combined


def clean_value(value, suffix=""):
    if pd.isna(value) or str(value).strip() == "":
        return "Unavailable"

    if isinstance(value, float) and value.is_integer():
        value = int(value)

    return str(value) + suffix


def player_headshot(url, name, size=90):

    import base64
    import re

    if isinstance(url, str):
        if re.fullmatch(
            r"assets/uefa_portraits/[0-9]+[.]jpg",
            url
        ):
            image_path = Path(url)

            if image_path.is_file():
                encoded = base64.b64encode(
                    image_path.read_bytes()
                ).decode("ascii")

                return (
                    f'<img src="data:image/jpeg;base64,{encoded}" '
                    f'alt="{escape(str(name))}" '
                    f'style="width:{size}px;height:{size}px;'
                    'object-fit:contain;border-radius:12px;'
                    'background:#080F35;'
                    'border:1px solid #28386D;">'
                )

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

    from club_colors import get_club_colors

    colors = get_club_colors(
        player.get("Team Slug")
    )

    primary = colors["primary"]
    secondary = colors["secondary"]
    foreground = colors["foreground"]

    def field(key):
        return escape(clean_value(player.get(key)))

    def physical(key, unit):

        value = pd.to_numeric(
            player.get(key),
            errors="coerce"
        )

        if pd.isna(value):
            return "—"

        return f"{value:g} {unit}"

    name = field("Player")
    team = field("Team")
    position = field("Position")
    country = field("Nationality")
    age = field("Age")
    source = field("Source")

    height = physical("Height CM", "cm")
    weight = physical("Weight KG", "kg")

    number = player.get("Display Shirt Number")

    shirt = (
        "#" + field("Display Shirt Number")
        if pd.notna(number)
        else ""
    )

    official = player.get("Source") == "UEFA"

    photo = player_headshot(
        player.get("Player Image"),
        player["Player"],
        90
    )

    if position == "Goalkeeper":

        stat_fields = [
            ("Matches", "Matches Played"),
            ("Clean sheets", "Clean Sheets"),
            ("Conceded", "Goals Conceded"),
            ("Saves", "Saves")
        ]

    else:

        stat_fields = [
            ("Matches", "Matches Played"),
            ("Goals", "Goals"),
            ("Assists", "Assists"),
            ("Minutes", "Minutes Played")
        ]

    stats = ""

    for label, key in stat_fields:

        value = player.get(key)

        display = (
            field(key)
            if pd.notna(value)
            else "—"
        )

        stats += f"""
        <div style="
            background:#FFFFFF;
            border:1px solid #E1E7F0;
            border-radius:10px;
            padding:12px 5px;
            text-align:center;">

            <div style="
                font-size:20px;
                font-weight:750;
                color:#14254D;">
                {display}
            </div>

            <div style="
                font-size:11px;
                color:#52627C;">
                {label}
            </div>
        </div>
        """

    status = (
        "Official UEFA snapshot"
        if official
        else "Provisional roster addition"
    )

    status_color = (
        "#166534" if official else "#92400E"
    )

    notes = []

    if player.get("Biography Status") == (
        "Provisional provider match"
    ):
        notes.append(
            "Biography: "
            + field("Biography Source")
            + " · Provisional match"
        )

    if pd.notna(player.get("API Ninjas Player ID")):

        notes.append(
            "API Ninjas · Supplemental attributes"
        )

    if player.get("Shirt Number Source") == (
        "API Ninjas club roster"
    ):
        notes.append(
            "Shirt number: club roster"
        )

    if not official:

        notes.append(
            "UEFA registration unconfirmed"
        )

    note_html = "<br>".join(notes)

    st.html(f"""
    <div style="
        background:#F5F7FC;
        border:1px solid #DCE5F0;
        border-radius:16px;
        overflow:hidden;
        box-sizing:border-box;
        margin-bottom:10px;
        color:#14254D;
        box-shadow:0 5px 16px rgba(0,0,0,.12);">

        <div style="
            background:{primary};
            color:{foreground};
            padding:16px;
            min-height:150px;
            display:flex;
            align-items:center;
            flex-wrap:wrap;
            gap:12px;">

            {photo}

            <div style="
                flex:1 1 140px;
                min-width:0;
                overflow-wrap:anywhere;">

                <div style="
                    font-size:27px;
                    font-weight:800;">
                    {shirt}
                </div>

                <div style="
                    font-size:18px;
                    font-weight:750;">
                    {name}
                </div>

                <div style="font-size:12px;">
                    {team} · {position}
                </div>

                <div style="
                    font-size:12px;
                    margin-top:5px;">
                    {country} | Age: {age}
                </div>
            </div>
        </div>

        <div style="
            height:7px;
            background:{secondary};">
        </div>

        <div style="padding:14px;">

            <div style="
                display:grid;
                grid-template-columns:
                    repeat(2,minmax(0,1fr));
                gap:8px;
                margin-bottom:12px;">

                <div style="
                    background:#E8EDF6;
                    padding:9px;
                    border-radius:8px;
                    text-align:center;">

                    <div style="font-size:11px;">
                        Height
                    </div>

                    <div style="font-weight:700;">
                        {height}
                    </div>
                </div>

                <div style="
                    background:#E8EDF6;
                    padding:9px;
                    border-radius:8px;
                    text-align:center;">

                    <div style="font-size:11px;">
                        Weight
                    </div>

                    <div style="font-weight:700;">
                        {weight}
                    </div>
                </div>

            </div>

            <div style="
                display:grid;
                grid-template-columns:
                    repeat(2,minmax(0,1fr));
                gap:8px;">
                {stats}
            </div>

            <div style="
                margin-top:12px;
                font-size:11px;
                font-weight:650;
                color:{status_color};">
                {source} · {status}
            </div>

            <div style="
                min-height:52px;
                margin-top:5px;
                font-size:10px;
                line-height:1.6;
                color:#79551B;">
                {note_html}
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
        "UEFA Champions League 2026–27 | "
        "Player performance and squad analytics"
    )

    st.markdown(
        "Primary statistics: "
        "[UEFA](https://www.uefa.com/uefachampionsleague/statistics/players/) "
        "| Supplemental biographies: "
        "[Football-Data.org](https://www.football-data.org/) "
        "and [SportScore](https://sportscore.com/)"
    )

    df["Position"] = df["Position"].fillna("Unknown")

    image_count = df["Player Image"].map(
        lambda x: isinstance(x, str)
        and Path(x).is_file()
    ).sum()

    performance_count = df[
        "Minutes Played"
    ].notna().sum()

    goalkeeper_count = df[
        "Saves"
    ].notna().sum()

    age_count = df["Age"].notna().sum()

    a, b, c = st.columns(3)

    a.metric("Player Records", len(df))
    b.metric("Clubs Represented", df["Team"].nunique())
    c.metric("Local Headshots", int(image_count))

    d, e, f = st.columns(3)

    d.metric("Performance Records", int(performance_count))
    e.metric("Goalkeeper Statistics", int(goalkeeper_count))
    f.metric("Known Ages", int(age_count))

    dates = df["Snapshot Date"].dropna()

    if not dates.empty:
        st.caption(
            "Player statistics snapshot: "
            + str(dates.max())
            + " | Saved data, not a live feed."
        )

    st.caption(
        "UEFA performance records are supplemented "
        "with provisional provider biographies. "
        "Missing values are not treated as zero."
    )

    squads, profiles, demographics, leaderboards, comparisons = st.tabs([
        "Club Players",
        "Player Profiles",
        "Squad Analytics",
        "Leaderboards",
        "Player Comparison"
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

        if team == "FC Barcelona":
            st.caption(
                "Official UEFA registered squad snapshot."
            )
        else:
            st.caption(
                "UEFA performance records and provisional "
                "provider roster additions. Official registration "
                "of supplementary players is not confirmed."
            )

        st.caption(f"{len(squad)} player records")

        col1, col2 = st.columns(2)

        position = col1.selectbox(
            "Position",
            ["All Positions"] +
            sorted(squad["Position"].unique())
        )

        search = col2.text_input("Search player")

        source_filter = st.radio(
            "Player data coverage",
            [
                "All Players",
                "Official UEFA Records",
                "Provisional Additions"
            ],
            horizontal=True,
            key="player_source_filter"
        )

        if source_filter == "Official UEFA Records":
            squad = squad[
                squad["Source"].eq("UEFA")
            ]

        elif source_filter == "Provisional Additions":
            squad = squad[
                squad["Verification Status"].eq(
                    "Provisional roster addition"
                )
            ]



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

        def profile_metric(key, decimals=0, suffix=""):

            value = pd.to_numeric(
                player.get(key),
                errors="coerce"
            )

            if pd.isna(value):
                return "N/A"

            return f"{value:,.{decimals}f}{suffix}"

        st.subheader("Season Performance")

        if pd.isna(player.get("Minutes Played")):

            st.info(
                "Performance statistics are unavailable "
                "for this player in the current snapshot."
            )

        else:

            if player["Position"] == "Goalkeeper":

                groups = [
                    [
                        ("Matches", "Matches Played", 0, ""),
                        ("Minutes", "Minutes Played", 0, ""),
                        ("Saves", "Saves", 0, "")
                    ],
                    [
                        ("Clean Sheets", "Clean Sheets", 0, ""),
                        ("Goals Conceded", "Goals Conceded", 0, ""),
                        ("Penalty Saves", "Penalty Saves", 0, "")
                    ],
                    [
                        ("Punches", "Punches", 0, ""),
                        ("Saves per 90", "Saves per 90", 2, ""),
                        (
                            "Conceded per 90",
                            "Goals Conceded per 90",
                            2, ""
                        )
                    ],
                    [
                        (
                            "Est. Save Percentage",
                            "Estimated Save Percentage",
                            2, "%"
                        ),
                        (
                            "Minutes per Match",
                            "Minutes per Match",
                            1, ""
                        ),
                        (
                            "Top Speed",
                            "Top Speed KMH",
                            2, " km/h"
                        )
                    ]
                ]

            else:

                groups = [
                    [
                        ("Matches", "Matches Played", 0, ""),
                        ("Minutes", "Minutes Played", 0, ""),
                        ("Goals", "Goals", 0, "")
                    ],
                    [
                        ("Assists", "Assists", 0, ""),
                        (
                            "Goal Contributions",
                            "Goal Contributions",
                            0, ""
                        ),
                        (
                            "Minutes per Match",
                            "Minutes per Match",
                            1, ""
                        )
                    ],
                    [
                        (
                            "Goals per 90",
                            "Goals per 90",
                            2, ""
                        ),
                        (
                            "Assists per 90",
                            "Assists per 90",
                            2, ""
                        ),
                        (
                            "Contributions per 90",
                            "Goal Contributions per 90",
                            2, ""
                        )
                    ],
                    [
                        (
                            "Distance Covered",
                            "Distance KM",
                            2, " km"
                        ),
                        (
                            "Distance per 90",
                            "Distance per 90",
                            2, " km"
                        ),
                        (
                            "Top Speed",
                            "Top Speed KMH",
                            2, " km/h"
                        )
                    ]
                ]

            for group in groups:

                columns = st.columns(3)

                for column, item in zip(columns, group):

                    label, key, decimals, suffix = item

                    column.metric(
                        label,
                        profile_metric(
                            key,
                            decimals,
                            suffix
                        )
                    )

            minutes = pd.to_numeric(
                player.get("Minutes Played"),
                errors="coerce"
            )

            if pd.notna(minutes) and minutes < 180:

                st.caption(
                    "Small playing-time sample. "
                    "Per-90 statistics may be unstable."
                )

            if player["Position"] == "Goalkeeper":

                st.caption(
                    "Estimated save percentage is calculated "
                    "from saves divided by saves plus goals "
                    "conceded. It is not an official UEFA metric."
                )

        st.divider()
        st.subheader("Player Information")

        bio = pd.DataFrame({
            "Attribute": [
                "Full Display Name",
                "Club",
                "Position",
                "Nationality",
                "Age",
                "Height (cm)",
                "Weight (kg)",
                "Display Shirt Number",
                "Official UEFA Shirt Number",
                "Club Shirt Number",
                "Shirt Number Source",
                "Physical Biography Source",
                "Roster Status",
                "UEFA Player ID",
                "Primary Source",
                "Verification Status",
                "Biography Source",
                "Identity Match Status"
            ],
            "Value": [
                clean_value(player.get(key))
                for key in [
                    "Player",
                    "Team",
                    "Position",
                    "Nationality",
                    "Age",
                    "Height CM",
                    "Weight KG",
                    "Display Shirt Number",
                    "UEFA Shirt Number",
                    "Club Shirt Number",
                    "Shirt Number Source",
                    "Physical Biography Source",
                    "Roster Status",
                    "UEFA Player ID",
                    "Source",
                    "Verification Status",
                    "Biography Source",
                    "Identity Match Status"
                ]
            ]
        })

        st.dataframe(
            bio,
            hide_index=True,
            width="stretch"
        )

        st.caption(
            "Performance statistics reflect the "
            "imported UEFA season snapshot."
        )

        st.caption(
            "Data snapshot: "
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

    with leaderboards:

        st.subheader("Player Performance Leaderboards")

        st.caption(
            "Rank players using the available "
            "UEFA performance snapshot."
        )

        category = st.radio(
            "Performance category",
            [
                "Attacking",
                "Physical",
                "Goalkeeping",
                "Playing Time"
            ],
            horizontal=True,
            key="leaderboard_category"
        )

        categories = {
            "Attacking": [
                "Goals",
                "Assists",
                "Goal Contributions",
                "Goals per 90",
                "Assists per 90",
                "Goal Contributions per 90"
            ],
            "Physical": [
                "Distance KM",
                "Distance per 90",
                "Top Speed KMH"
            ],
            "Goalkeeping": [
                "Saves",
                "Clean Sheets",
                "Penalty Saves",
                "Punches",
                "Estimated Save Percentage",
                "Saves per 90",
                "Goals Conceded per 90"
            ],
            "Playing Time": [
                "Minutes Played",
                "Matches Played",
                "Minutes per Match"
            ]
        }

        col1, col2 = st.columns(2)

        metric = col1.selectbox(
            "Ranking metric",
            categories[category],
            key="leaderboard_metric"
        )

        club = col2.selectbox(
            "Club",
            ["All Clubs"] +
            sorted(df["Team"].dropna().unique()),
            key="leaderboard_club"
        )

        ranked = df[
            df["Source"].eq("UEFA")
        ].copy()

        if category == "Goalkeeping":
            ranked = ranked[
                ranked["Position"].eq("Goalkeeper")
            ]

        elif category == "Attacking":
            ranked = ranked[
                ranked["Position"].ne("Goalkeeper")
            ]

        if club != "All Clubs":
            ranked = ranked[
                ranked["Team"].eq(club)
            ]

        if category != "Goalkeeping":

            positions = st.multiselect(
                "Positions",
                sorted(
                    ranked["Position"].dropna().unique()
                ),
                key="leaderboard_positions"
            )

            if positions:
                ranked = ranked[
                    ranked["Position"].isin(positions)
                ]

        minimum = st.slider(
            "Minimum minutes played",
            min_value=0,
            max_value=450,
            value=180,
            step=30,
            key="leaderboard_minutes"
        )

        limit = st.selectbox(
            "Number of players",
            [10, 20, 30, 50, 100],
            key="leaderboard_limit"
        )

        ranked["Minutes Played"] = pd.to_numeric(
            ranked["Minutes Played"],
            errors="coerce"
        )

        ranked[metric] = pd.to_numeric(
            ranked[metric],
            errors="coerce"
        )

        ranked = ranked[
            ranked["Minutes Played"].ge(minimum)
            & ranked[metric].notna()
        ].copy()

        ascending = metric == "Goals Conceded per 90"

        ranked = ranked.sort_values(
            [metric, "Minutes Played", "Player"],
            ascending=[ascending, False, True]
        )

        count = len(ranked)

        ranked = ranked.head(limit).copy()

        ranked.insert(
            0,
            "Rank",
            range(1, len(ranked) + 1)
        )

        st.caption(
            f"{count} eligible players | "
            f"Showing {len(ranked)}"
        )

        if ranked.empty:

            st.info(
                "No players meet the selected criteria."
            )

        else:

            best = ranked.iloc[0]

            a, b, c = st.columns(3)

            a.metric(
                "Leading Player",
                str(best["Player"])
            )

            b.metric(
                metric,
                f'{best[metric]:.2f}'
            )

            c.metric(
                "Eligible Players",
                count
            )

            chart_data = ranked.head(20).copy()

            chart_data["Player Label"] = (
                chart_data["Player"]
                + " - "
                + chart_data["Team"]
            )

            fig = px.bar(
                chart_data,
                x=metric,
                y="Player Label",
                orientation="h",
                title=f"Leading Players: {metric}",
                hover_data=[
                    "Team",
                    "Position",
                    "Minutes Played"
                ],
                color_discrete_sequence=["#3264FF"]
            )

            fig.update_yaxes(
                autorange="reversed",
                title=None
            )

            fig.update_layout(
                height=max(
                    350,
                    len(chart_data) * 30 + 100
                ),
                template="plotly_dark",
                paper_bgcolor="#050B30",
                plot_bgcolor="#101C50"
            )

            st.plotly_chart(
                fig,
                width="stretch"
            )

            fields = list(dict.fromkeys([
                "Rank",
                "Player",
                "Team",
                "Position",
                "Minutes Played",
                metric
            ]))

            st.dataframe(
                ranked[fields],
                hide_index=True,
                width="stretch"
            )

            st.download_button(
                "Download Leaderboard CSV",
                ranked[fields].to_csv(index=False),
                file_name="player_leaderboard.csv",
                mime="text/csv"
            )

        st.caption(
            "Rankings exclude missing statistics. "
            "Supplemental player identities may be "
            "provisional. Rankings depend on the "
            "available snapshot and filters."
        )

        if metric == "Estimated Save Percentage":

            st.caption(
                "Estimated save percentage is not "
                "an official UEFA save percentage."
            )

        if minimum < 180:

            st.warning(
                "Small playing-time samples can "
                "distort performance rankings."
            )

    with comparisons:
        from player_comparison import render_player_comparison
        render_player_comparison(df, player_card)
