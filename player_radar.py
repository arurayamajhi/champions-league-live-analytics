import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from club_colors import get_club_colors


OUTFIELD_METRICS = {
    "Goals per 90": "Goals / 90",
    "Assists per 90": "Assists / 90",
    "Goal Contributions per 90": "G+A / 90",
    "Distance per 90": "Distance / 90",
    "Top Speed KMH": "Top Speed",
    "Minutes per Match": "Minutes / Match"
}

GOALKEEPER_METRICS = {
    "Saves per 90": "Saves / 90",
    "Goals Conceded per 90": "Conceding Prevention",
    "Estimated Save Percentage": "Est. Save %",
    "Clean Sheets": "Clean Sheets",
    "Minutes per Match": "Minutes / Match"
}


def calculate_percentiles(
    df, player, metrics, minimum=180
):

    peers = df[
        df["Source"].eq("UEFA")
        & df["Position"].eq(player["Position"])
    ].copy()

    minutes = pd.to_numeric(
        peers["Minutes Played"],
        errors="coerce"
    )

    peers = peers[
        minutes.ge(minimum)
    ].copy()

    results = {}

    for metric, label in metrics.items():

        values = pd.to_numeric(
            peers[metric],
            errors="coerce"
        ).dropna()

        value = pd.to_numeric(
            player.get(metric),
            errors="coerce"
        )

        if pd.isna(value) or len(values) < 5:
            continue

        if metric == "Goals Conceded per 90":
            better = (values > value).sum()
        else:
            better = (values < value).sum()

        tied = (values == value).sum()

        percentile = (
            (better + 0.5 * tied)
            / len(values) * 100
        )

        results[label] = {
            "percentile": round(percentile, 1),
            "value": value,
            "peers": len(values)
        }

    return results


def render_player_radar(df, a, b):

    st.divider()
    st.subheader("Performance Radar")

    if a["Position"] != b["Position"]:

        st.info(
            "Select two players in the same position "
            "for a meaningful percentile comparison."
        )
        return

    minimum = st.slider(
        "Minimum minutes for radar reference group",
        min_value=90,
        max_value=450,
        value=180,
        step=30,
        key="radar_minimum_minutes"
    )

    for player in [a, b]:

        minutes = pd.to_numeric(
            player.get("Minutes Played"),
            errors="coerce"
        )

        if pd.isna(minutes) or minutes < minimum:

            st.info(
                f'{player["Player"]} does not meet '
                'the selected playing-time threshold.'
            )
            return

    metrics = (
        GOALKEEPER_METRICS
        if a["Position"] == "Goalkeeper"
        else OUTFIELD_METRICS
    )

    first = calculate_percentiles(
        df, a, metrics, minimum
    )

    second = calculate_percentiles(
        df, b, metrics, minimum
    )

    shared = [
        label for label in metrics.values()
        if label in first and label in second
    ]

    if len(shared) < 3:

        st.info(
            "Insufficient shared statistics "
            "for a reliable radar chart."
        )
        return

    fig = go.Figure()

    used_colors = []

    for player, results in [
        (a, first),
        (b, second)
    ]:

        palette = get_club_colors(
            player["Team Slug"]
        )

        color = palette["primary"]

        if color in ["#FFFFFF", "#151515"]:
            color = palette["secondary"]

        if color in used_colors:
            color = "#A78BFA"

        used_colors.append(color)

        scores = [
            results[label]["percentile"]
            for label in shared
        ]

        fig.add_trace(go.Scatterpolar(
            r=scores + [scores[0]],
            theta=shared + [shared[0]],
            fill="toself",
            name=player["Player"],
            line=dict(
                color=color,
                width=3
            ),
            opacity=0.75,
            hovertemplate=(
                "%{theta}: %{r:.1f} percentile"
                "<extra></extra>"
            )
        ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#050B30",
        polar=dict(
            bgcolor="#101C50",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[0, 25, 50, 75, 100]
            )
        ),
        height=500,
        legend=dict(
            orientation="h",
            y=-0.15
        ),
        margin=dict(
            l=75, r=75, t=45, b=65
        )
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

    rows = []

    for label in shared:

        rows.append({
            "Metric": label,
            "Player 1 Percentile":
                first[label]["percentile"],
            "Player 2 Percentile":
                second[label]["percentile"],
            "Reference Players":
                first[label]["peers"]
        })

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch"
    )

    st.caption(
        f'Reference group: {a["Position"]}s '
        f'with at least {minimum} minutes played. '
        'Each percentile uses available records '
        'for that metric.'
    )

    st.caption(
        "Lower goals conceded per 90 receives a "
        "higher percentile. Save frequency, distance "
        "and playing time describe performance "
        "characteristics, not overall player quality."
    )
