CLUB_COLORS = {
    "aek-athens": ("#FCD116", "#151515"),
    "arsenal": ("#EF0107", "#FFFFFF"),
    "as-roma": ("#8E1F2F", "#F5AB29"),
    "aston-villa": ("#7A263A", "#95BFE5"),
    "atletico-madrid": ("#CB3524", "#FFFFFF"),
    "borussia-dortmund": ("#FDE100", "#151515"),
    "club-brugge": ("#0070B8", "#151515"),
    "como": ("#0055A5", "#FFFFFF"),
    "fc-barcelona": ("#A50044", "#004D98"),
    "fc-bayern-munich": ("#DC052D", "#FFFFFF"),
    "fc-porto": ("#005DAA", "#FFFFFF"),
    "fc-shakhtar-donetsk": ("#F47721", "#151515"),
    "fenerbahce": ("#FBE000", "#14234B"),
    "feyenoord": ("#D71920", "#FFFFFF"),
    "fk-bodoglimt": ("#F9DD16", "#151515"),
    "galatasaray": ("#A90432", "#FDB912"),
    "inter-milan": ("#0068A8", "#151515"),
    "lask-linz": ("#151515", "#FFFFFF"),
    "liverpool": ("#C8102E", "#FFFFFF"),
    "losc-lille": ("#D71930", "#172B54"),
    "manchester-city": ("#98C5E9", "#FFFFFF"),
    "manchester-united": ("#DA291C", "#151515"),
    "napoli": ("#12A0D7", "#FFFFFF"),
    "paris-saint-germain": ("#004170", "#DA291C"),
    "psv-eindhoven": ("#E52329", "#FFFFFF"),
    "rb-leipzig": ("#FFFFFF", "#DD0741"),
    "rc-lens": ("#D71920", "#FFD600"),
    "real-betis": ("#00954C", "#FFFFFF"),
    "real-madrid": ("#FFFFFF", "#C6A664"),
    "sabah-baku": ("#253B86", "#FFFFFF"),
    "sk-slavia-praha": ("#D71920", "#FFFFFF"),
    "slovan-bratislava": ("#72BCE8", "#FFFFFF"),
    "sporting-cp": ("#008057", "#FFFFFF"),
    "vfb-stuttgart": ("#FFFFFF", "#E32219"),
    "viking": ("#182C55", "#FFFFFF"),
    "villarreal-cf": ("#FFE500", "#17488B")
}


def luminance(color):

    rgb = [
        int(color[i:i+2], 16) / 255
        for i in (1, 3, 5)
    ]

    rgb = [
        v / 12.92 if v <= 0.04045
        else ((v + 0.055) / 1.055) ** 2.4
        for v in rgb
    ]

    return sum(
        v * w for v, w in zip(
            rgb, [0.2126, 0.7152, 0.0722]
        )
    )


def contrast_ratio(a, b):

    x, y = sorted([
        luminance(a), luminance(b)
    ])

    return (y + 0.05) / (x + 0.05)


def get_club_colors(team_slug):

    primary, secondary = CLUB_COLORS.get(
        team_slug,
        ("#1538F5", "#7945F5")
    )

    foreground = max(
        ["#FFFFFF", "#000000"],
        key=lambda color: contrast_ratio(
            primary, color
        )
    )

    return {
        "primary": primary,
        "secondary": secondary,
        "foreground": foreground,
        "surface": "#F5F7FC",
        "text": "#14254D"
    }
