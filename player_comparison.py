import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from club_colors import get_club_colors


def render_player_comparison(df, player_card):

    st.subheader("Head-to-Head Player Comparison")

    st.caption(
        "Compare player performance, physical attributes "
        "and playing-time efficiency."
    )

    available = df.copy()

    category = st.radio(
        "Player category",
        ["Outfield Players", "Goalkeepers", "All Players"],
        horizontal=True,
        key="compare_category"
    )

    if category == "Goalkeepers":
        available = available[
            available["Position"].eq("Goalkeeper")
        ]

    elif category == "Outfield Players":
        available = available[
            available["Position"].ne("Goalkeeper")
        ]

    performance_only = st.checkbox(
        "Only players with performance statistics",
        value=True,
        key="compare_performance_only"
    )

    if performance_only:
        available = available[
            available["Minutes Played"].notna()
        ]

    if len(available) < 2:
        st.info("Not enough players to compare.")
        return

    options = {
        f'{r["Player"]} — {r["Team"]} '
        f'({r["Player Slug"]})': i
        for i, r in available.iterrows()
    }

    labels = sorted(options)

    default_a = next(
        (
            i for i, label in enumerate(labels)
            if label.startswith("Erling Haaland —")
        ),
        0
    )

    default_b = next(
        (
            i for i, label in enumerate(labels)
            if label.startswith("Kylian Mbappé —")
        ),
        1
    )

    left, right = st.columns(2)

    selected_a = left.selectbox(
        "Player 1",
        labels,
        index=default_a,
        key="compare_player_a"
    )

    selected_b = right.selectbox(
        "Player 2",
        labels,
        index=default_b,
        key="compare_player_b"
    )

    a = available.loc[options[selected_a]]
    b = available.loc[options[selected_b]]

    if a["Player Slug"] == b["Player Slug"]:
        st.info("Select two different players.")
        return

    with left:
        player_card(a)

    with right:
        player_card(b)

    mode = st.radio(
        "Comparison mode",
        [
            "Season Totals",
            "Per 90 Minutes",
            "Physical Attributes"
        ],
        horizontal=True,
        key="compare_mode"
    )

    both_goalkeepers = (
        a["Position"] == "Goalkeeper"
        and b["Position"] == "Goalkeeper"
    )

    mixed_positions = (
        (a["Position"] == "Goalkeeper")
        != (b["Position"] == "Goalkeeper")
    )

    if mode == "Physical Attributes":

        fields = [
            "Age",
            "Height CM",
            "Weight KG",
            "Distance KM",
            "Distance per 90",
            "Top Speed KMH"
        ]

    elif mixed_positions:

        fields = (
            [
                "Matches Played",
                "Minutes Played",
                "Distance KM",
                "Top Speed KMH"
            ]
            if mode == "Season Totals"
            else [
                "Distance per 90",
                "Minutes per Match"
            ]
        )

        st.info(
            "Mixed-position comparison: "
            "showing common performance metrics."
        )

    elif both_goalkeepers:

        fields = (
            [
                "Matches Played",
                "Minutes Played",
                "Saves",
                "Clean Sheets",
                "Goals Conceded",
                "Penalty Saves",
                "Punches"
            ]
            if mode == "Season Totals"
            else [
                "Saves per 90",
                "Goals Conceded per 90",
                "Estimated Save Percentage"
            ]
        )

    else:

        fields = (
            [
                "Matches Played",
                "Minutes Played",
                "Goals",
                "Assists",
                "Goal Contributions",
                "Distance KM"
            ]
            if mode == "Season Totals"
            else [
                "Goals per 90",
                "Assists per 90",
                "Goal Contributions per 90",
                "Distance per 90"
            ]
        )

    def number(player, field):

        return pd.to_numeric(
            player.get(field),
            errors="coerce"
        )

    def display(value):

        if pd.isna(value):
            return "N/A"

        return f"{value:.2f}".rstrip("0").rstrip(".")

    name_a = str(a["Player"])
    name_b = str(b["Player"])

    label_a = name_a + " (Player 1)"
    label_b = name_b + " (Player 2)"

    rows = []

    for field in fields:

        va = number(a, field)
        vb = number(b, field)

        rows.append({
            "Metric": field,
            label_a: va,
            label_b: vb
        })

    comparison = pd.DataFrame(rows)

    st.subheader("Statistical Comparison")

    table = comparison.copy()

    table[label_a] = table[label_a].map(display)
    table[label_b] = table[label_b].map(display)

    st.dataframe(
        table,
        hide_index=True,
        width="stretch"
    )

    colors_a = get_club_colors(a["Team Slug"])
    colors_b = get_club_colors(b["Team Slug"])

    color_a = colors_a["primary"]
    color_b = colors_b["primary"]

    if color_a == "#FFFFFF":
        color_a = colors_a["secondary"]

    if color_b == "#FFFFFF":
        color_b = colors_b["secondary"]

    if color_a == color_b:
        color_b = "#A78BFA"

    comparable = comparison.dropna(
        subset=[label_a, label_b]
    ).copy()

    if not comparable.empty:

        max_values = comparable[
            [label_a, label_b]
        ].max(axis=1).replace(0, 1)

        fig = go.Figure()

        fig.add_trace(go.Bar(
            name=name_a,
            y=comparable["Metric"],
            x=(
                comparable[label_a]
                / max_values * 100
            ),
            customdata=comparable[label_a],
            orientation="h",
            marker_color=color_a,
            text=comparable[label_a].map(display),
            textposition="auto",
            hovertemplate=(
                "%{y}: %{customdata:.2f}"
                "<extra></extra>"
            )
        ))

        fig.add_trace(go.Bar(
            name=name_b,
            y=comparable["Metric"],
            x=(
                comparable[label_b]
                / max_values * 100
            ),
            customdata=comparable[label_b],
            orientation="h",
            marker_color=color_b,
            text=comparable[label_b].map(display),
            textposition="auto",
            hovertemplate=(
                "%{y}: %{customdata:.2f}"
                "<extra></extra>"
            )
        ))

        fig.update_layout(
            barmode="group",
            template="plotly_dark",
            paper_bgcolor="#050B30",
            plot_bgcolor="#101C50",
            height=max(
                350,
                len(comparable) * 65 + 100
            ),
            legend=dict(
                orientation="h",
                y=1.12
            ),
            xaxis=dict(
                range=[0, 115],
                showticklabels=False,
                title=None
            ),
            yaxis=dict(
                autorange="reversed",
                title=None
            ),
            margin=dict(
                l=10, r=20, t=65, b=20
            )
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

        st.caption(
            "Bar lengths are normalized separately "
            "for each metric. Labels show actual values. "
            "Longer bars do not always indicate better "
            "performance."
        )

    else:
        st.info(
            "No shared statistics are available "
            "for this comparison."
        )

    if mode == "Per 90 Minutes":

        for player in [a, b]:

            minutes = number(
                player, "Minutes Played"
            )

            if pd.notna(minutes) and minutes < 180:

                st.warning(
                    f'{player["Player"]}: small '
                    'playing-time sample. Interpret '
                    'per-90 metrics cautiously.'
                )

    if both_goalkeepers:

        st.caption(
            "Estimated save percentage is calculated "
            "from saves and goals conceded. "
            "It is not an official UEFA metric."
        )

    from player_radar import render_player_radar

    render_player_radar(df, a, b)

    st.download_button(
        "Download Player Comparison CSV",
        comparison.to_csv(index=False),
        file_name="player_comparison.csv",
        mime="text/csv",
        key="download_player_comparison"
    )

    st.caption(
        "Source: UEFA performance snapshots and "
        "supplemental provider biographies. "
        "Missing values are not treated as zero."
    )
