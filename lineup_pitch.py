import re
import base64
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from club_colors import get_club_colors

def parse_formation(formation):

    values = [
        int(n)
        for n in re.findall(r"\d+", str(formation))
    ]

    if (
        len(values) >= 2
        and sum(values) == 10
        and all(1 <= n <= 6 for n in values)
    ):
        return values

    return None

def calculate_positions(players, formation):

    rows = parse_formation(formation)

    if rows is None or len(players) != 11:
        return []

    groups = {
        "G": [],
        "D": [],
        "M": [],
        "F": []
    }

    for player in players:

        position = player.get("position")

        if position not in groups:
            return []

        groups[position].append(player)

    if len(groups["G"]) != 1:
        return []

    outfield = (
        groups["D"]
        + groups["M"]
        + groups["F"]
    )

    positions = [{
        **groups["G"][0],
        "x": 50,
        "y": 9
    }]

    offset = 0

    for index, count in enumerate(rows):

        y = 29 + (
            index * 55 / max(len(rows) - 1, 1)
        )

        line = outfield[offset:offset + count]

        for slot, player in enumerate(line):

            x = (slot + 1) * 100 / (count + 1)

            positions.append({
                **player,
                "x": x,
                "y": y
            })

        offset += count

    return positions

def local_portrait(value):

    if value is None or pd.isna(value):
        return None

    path = Path(str(value))

    if not path.is_file():
        return None

    if path.suffix.lower() not in [
        ".png", ".jpg", ".jpeg", ".webp"
    ]:
        return None

    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp"
    }[path.suffix.lower()]

    encoded = base64.b64encode(
        path.read_bytes()
    ).decode("ascii")

    return f"data:{mime};base64,{encoded}"

def create_pitch(
    players,
    formation,
    team_slug,
    team_name="",
    show_portraits=True
):

    positions = calculate_positions(
        players, formation
    )

    if not positions:
        return None

    colors = get_club_colors(team_slug)

    primary = colors.get("primary", "#3264FF")
    foreground = colors.get("foreground", "#FFFFFF")

    fig = go.Figure()

    for index in range(10):

        fig.add_shape(
            type="rect",
            x0=0, x1=100,
            y0=index * 10,
            y1=(index + 1) * 10,
            line_width=0,
            fillcolor=(
                "#267A50"
                if index % 2 == 0
                else "#31865A"
            ),
            layer="below"
        )

    def rectangle(x0, y0, x1, y1):

        fig.add_shape(
            type="rect",
            x0=x0, x1=x1,
            y0=y0, y1=y1,
            line=dict(
                color="white",
                width=1.4
            )
        )

    rectangle(2, 2, 98, 98)
    rectangle(25, 2, 75, 17)
    rectangle(38, 2, 62, 7)
    rectangle(25, 83, 75, 98)
    rectangle(38, 93, 62, 98)

    fig.add_shape(
        type="line",
        x0=2, x1=98,
        y0=50, y1=50,
        line=dict(color="white", width=1.4)
    )

    fig.add_shape(
        type="circle",
        x0=39, x1=61,
        y0=42, y1=58,
        line=dict(color="white", width=1.4)
    )

    for player in positions:

        x = player["x"]
        y = player["y"]

        name = str(
            player.get("name") or "Unknown"
        )

        number = player.get("number")
        shirt = str(number) if number is not None else "-"

        image = None

        if show_portraits:
            image = local_portrait(
                player.get("local_portrait")
            )

        fig.add_trace(go.Scatter(
            x=[x],
            y=[y],
            mode="markers+text",
            marker=dict(
                size=44,
                color=primary,
                line=dict(
                    color="white",
                    width=2
                )
            ),
            text=["" if image else shirt],
            textfont=dict(
                color=foreground,
                size=16
            ),
            textposition="middle center",
            customdata=[[
                name,
                shirt,
                player.get("position", ""),
                player.get("mapping_status", "Unlinked")
            ]],
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Shirt: %{customdata[1]}<br>"
                "Position: %{customdata[2]}<br>"
                "%{customdata[3]}"
                "<extra></extra>"
            ),
            showlegend=False
        ))

        if image:

            fig.add_layout_image(
                dict(
                    source=image,
                    x=x,
                    y=y,
                    xref="x",
                    yref="y",
                    sizex=10,
                    sizey=9,
                    xanchor="center",
                    yanchor="middle",
                    sizing="contain",
                    layer="above"
                )
            )

            fig.add_annotation(
                x=x+4,
                y=y-3,
                text=shirt,
                showarrow=False,
                bgcolor="#14254D",
                font=dict(
                    color="white",
                    size=11
                )
            )

        label = name.split()[-1]

        if player.get("captain"):
            label += " (C)"

        fig.add_annotation(
            x=x,
            y=y-6.5,
            text=label,
            hovertext=name,
            showarrow=False,
            bgcolor="#102B50",
            borderpad=3,
            font=dict(
                color="white",
                size=11
            )
        )

    fig.update_xaxes(
        range=[0, 100],
        visible=False,
        fixedrange=True
    )

    fig.update_yaxes(
        range=[0, 100],
        visible=False,
        fixedrange=True
    )

    fig.update_layout(
        title=f"{team_name} | {formation}",
        height=590,
        margin=dict(l=10, r=10, t=50, b=10),
        paper_bgcolor="#111D65",
        plot_bgcolor="#267A50",
        font=dict(color="white"),
        hovermode="closest",
        showlegend=False
    )

    return fig
