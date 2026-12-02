import sqlite3
import pandas as pd
import math


def load_training_data(db_path="champions_league.db"):

    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            """
            SELECT home, away, home_score, away_score, time
            FROM matches
            WHERE status = 'finished'
            """,
            conn
        )

    for column in ["home_score", "away_score"]:

        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

        if df[column].isna().any():
            raise ValueError("Invalid match scores")

        if (df[column] < 0).any():
            raise ValueError("Negative match scores")

        if (df[column] % 1 != 0).any():
            raise ValueError("Non-integer match scores")

        df[column] = df[column].astype(int)

    df["time"] = pd.to_datetime(
        df["time"],
        utc=True,
        errors="coerce"
    )

    if df["time"].isna().any():
        raise ValueError("Invalid match dates")

    if df.duplicated(["home", "away", "time"]).any():
        raise ValueError("Duplicate matches detected")

    if df.empty:
        raise ValueError("No completed matches available")

    return df.sort_values("time").reset_index(drop=True)


def league_statistics(df):

    home_average = float(df["home_score"].mean())
    away_average = float(df["away_score"].mean())

    return {
        "matches": len(df),
        "home_goals": int(df["home_score"].sum()),
        "away_goals": int(df["away_score"].sum()),
        "average_home_goals": home_average,
        "average_away_goals": away_average,
        "average_total_goals": home_average + away_average,
        "home_advantage": (
            home_average / away_average
            if away_average > 0 else None
        ),
        "home_win_rate": float(
            (df["home_score"] > df["away_score"]).mean()
        ),
        "draw_rate": float(
            (df["home_score"] == df["away_score"]).mean()
        ),
        "away_win_rate": float(
            (df["home_score"] < df["away_score"]).mean()
        )
    }


def calculate_team_strengths(df, prior_matches=5):

    stats = league_statistics(df)

    league_average = (
        stats["average_total_goals"] / 2
    )

    if league_average <= 0:
        raise ValueError("League scoring average must be positive")

    teams = sorted(
        set(df["home"]) | set(df["away"])
    )

    records = []

    for team in teams:

        home = df[df["home"] == team]
        away = df[df["away"] == team]

        played = len(home) + len(away)

        goals_for = (
            home["home_score"].sum()
            + away["away_score"].sum()
        )

        goals_against = (
            home["away_score"].sum()
            + away["home_score"].sum()
        )

        smoothed_attack = (
            goals_for + prior_matches * league_average
        ) / (played + prior_matches)

        smoothed_defense = (
            goals_against + prior_matches * league_average
        ) / (played + prior_matches)

        attack_strength = (
            smoothed_attack / league_average
        )

        defensive_vulnerability = (
            smoothed_defense / league_average
        )

        records.append({
            "Team": team,
            "Matches": played,
            "Goals For": int(goals_for),
            "Goals Against": int(goals_against),
            "Attack Strength": attack_strength,
            "Defensive Vulnerability": defensive_vulnerability,
            "Overall Strength": (
                attack_strength / defensive_vulnerability
            )
        })

    return pd.DataFrame(records)


def expected_goals(home_team, away_team, df):

    if home_team == away_team:
        raise ValueError("Select two different teams")

    stats = league_statistics(df)

    ratings = calculate_team_strengths(df).set_index("Team")

    if home_team not in ratings.index:
        raise ValueError(f"Unknown home team: {home_team}")

    if away_team not in ratings.index:
        raise ValueError(f"Unknown away team: {away_team}")

    home = ratings.loc[home_team]
    away = ratings.loc[away_team]

    home_expected = (
        stats["average_home_goals"]
        * home["Attack Strength"]
        * away["Defensive Vulnerability"]
    )

    away_expected = (
        stats["average_away_goals"]
        * away["Attack Strength"]
        * home["Defensive Vulnerability"]
    )

    return float(home_expected), float(away_expected)


def poisson_probability(goals, expected):

    if goals < 0 or int(goals) != goals:
        raise ValueError("Goals must be a non-negative integer")

    if not math.isfinite(expected) or expected < 0:
        raise ValueError("Invalid expected goals")

    return (
        math.exp(-expected)
        * expected ** goals
        / math.factorial(int(goals))
    )


def goal_distribution(expected, max_goals=20):

    probabilities = [
        poisson_probability(goals, expected)
        for goals in range(max_goals + 1)
    ]

    total = sum(probabilities)

    if total < 0.999999:
        raise ValueError("Goal distribution range too small")

    return [
        probability / total
        for probability in probabilities
    ]


def predict_match(home_team, away_team, df):

    home_xg, away_xg = expected_goals(
        home_team, away_team, df
    )

    home_probs = goal_distribution(home_xg)
    away_probs = goal_distribution(away_xg)

    home_win = 0.0
    draw = 0.0
    away_win = 0.0
    both_score = 0.0
    over_25 = 0.0

    scorelines = []

    for h, hp in enumerate(home_probs):
        for a, ap in enumerate(away_probs):

            probability = hp * ap

            if h > a:
                home_win += probability
            elif h == a:
                draw += probability
            else:
                away_win += probability

            if h > 0 and a > 0:
                both_score += probability

            if h + a >= 3:
                over_25 += probability

            scorelines.append({
                "Home Goals": h,
                "Away Goals": a,
                "Probability": probability
            })

    scorelines = sorted(
        scorelines,
        key=lambda x: x["Probability"],
        reverse=True
    )

    best = scorelines[0]

    outcomes = {
        "Home Win": home_win,
        "Draw": draw,
        "Away Win": away_win
    }

    assert abs(
        home_win + draw + away_win - 1
    ) < 0.000001

    return {
        "Home Team": home_team,
        "Away Team": away_team,
        "Home Expected Goals": home_xg,
        "Away Expected Goals": away_xg,
        "Home Win Probability": home_win,
        "Draw Probability": draw,
        "Away Win Probability": away_win,
        "Predicted Outcome": max(
            outcomes, key=outcomes.get
        ),
        "Predicted Score": (
            f'{best["Home Goals"]}-'
            f'{best["Away Goals"]}'
        ),
        "Scoreline Probability": best["Probability"],
        "Both Teams Score Probability": both_score,
        "Over 2.5 Goals Probability": over_25,
        "Under 2.5 Goals Probability": 1 - over_25,
        "Top Scorelines": scorelines[:5]
    }


def predict_upcoming_fixtures(
    db_path="champions_league.db"
):

    training = load_training_data(db_path)

    with sqlite3.connect(db_path) as conn:
        fixtures = pd.read_sql_query(
            """
            SELECT home, away, time, url
            FROM matches
            WHERE status = 'upcoming'
            """,
            conn
        )

    fixtures["time"] = pd.to_datetime(
        fixtures["time"],
        utc=True,
        errors="coerce"
    )

    now = pd.Timestamp.now(tz="UTC")
    cutoff = training["time"].max()

    fixtures = fixtures.dropna(subset=["time"])

    fixtures = fixtures[
        (fixtures["time"] > now)
        & (fixtures["time"] > cutoff)
    ]

    fixtures = fixtures.drop_duplicates(
        subset=["home", "away", "time"]
    ).sort_values("time")

    predictions = []
    skipped = []

    for _, fixture in fixtures.iterrows():

        try:
            result = predict_match(
                fixture["home"],
                fixture["away"],
                training
            )

            result["Kickoff"] = fixture["time"]
            result["Training Matches"] = len(training)
            result["Training Cutoff"] = cutoff
            result["Generated At"] = now
            result["Match URL"] = fixture["url"]

            predictions.append(result)

        except (ValueError, KeyError) as e:

            skipped.append({
                "Home Team": fixture["home"],
                "Away Team": fixture["away"],
                "Reason": str(e)
            })

    return pd.DataFrame(predictions), pd.DataFrame(skipped)


def backtest_model(df, minimum_training_matches=18):

    df = df.sort_values("time").reset_index(drop=True)

    records = []
    skipped = []

    for kickoff, games in df.groupby("time", sort=True):

        availability_cutoff = kickoff - pd.Timedelta(hours=4)

        training = df[
            df["time"] <= availability_cutoff
        ]

        if len(training) < minimum_training_matches:
            continue

        teams = set(training["home"]) | set(training["away"])

        for _, match in games.iterrows():

            home = match["home"]
            away = match["away"]

            if home not in teams or away not in teams:
                skipped.append({
                    "Home Team": home,
                    "Away Team": away,
                    "Reason": "Insufficient historical data"
                })
                continue

            result = predict_match(home, away, training)

            home_score = int(match["home_score"])
            away_score = int(match["away_score"])

            if home_score > away_score:
                actual = "Home Win"
            elif home_score == away_score:
                actual = "Draw"
            else:
                actual = "Away Win"

            actual_score = f"{home_score}-{away_score}"

            probability_keys = {
                "Home Win": "Home Win Probability",
                "Draw": "Draw Probability",
                "Away Win": "Away Win Probability"
            }

            actual_probability = result[
                probability_keys[actual]
            ]

            baseline_stats = league_statistics(training)

            baseline_probs = {
                "Home Win": baseline_stats["home_win_rate"],
                "Draw": baseline_stats["draw_rate"],
                "Away Win": baseline_stats["away_win_rate"]
            }

            baseline_outcome = max(
                baseline_probs,
                key=baseline_probs.get
            )

            records.append({
                "Kickoff": kickoff,
                "Home Team": home,
                "Away Team": away,
                "Training Matches": len(training),
                "Training Cutoff": training["time"].max(),
                "Predicted Outcome": result["Predicted Outcome"],
                "Actual Outcome": actual,
                "Predicted Score": result["Predicted Score"],
                "Actual Score": actual_score,
                "Outcome Correct": (
                    result["Predicted Outcome"] == actual
                ),
                "Score Correct": (
                    result["Predicted Score"] == actual_score
                ),
                "Home Win Probability": result["Home Win Probability"],
                "Draw Probability": result["Draw Probability"],
                "Away Win Probability": result["Away Win Probability"],
                "Actual Outcome Probability": actual_probability,
                "Baseline Outcome": baseline_outcome,
                "Baseline Correct": baseline_outcome == actual,
                "Home Goal Error": abs(
                    result["Home Expected Goals"] - home_score
                ),
                "Away Goal Error": abs(
                    result["Away Expected Goals"] - away_score
                )
            })

    return pd.DataFrame(records), pd.DataFrame(skipped)


def evaluate_model(results):

    if results.empty:
        raise ValueError("No backtest results available")

    labels = ["Home Win", "Draw", "Away Win"]

    columns = [
        "Home Win Probability",
        "Draw Probability",
        "Away Win Probability"
    ]

    brier_scores = []
    log_losses = []

    for _, row in results.iterrows():

        probabilities = [
            float(row[column])
            for column in columns
        ]

        actual = row["Actual Outcome"]

        observed = [
            int(label == actual)
            for label in labels
        ]

        brier_scores.append(
            sum(
                (p - y) ** 2
                for p, y in zip(
                    probabilities, observed
                )
            )
        )

        actual_probability = probabilities[
            labels.index(actual)
        ]

        log_losses.append(
            -math.log(
                max(actual_probability, 1e-15)
            )
        )

    confusion = pd.crosstab(
        results["Actual Outcome"],
        results["Predicted Outcome"]
    ).reindex(
        index=labels,
        columns=labels,
        fill_value=0
    )

    class_metrics = []

    for label in labels:

        tp = int(confusion.loc[label, label])
        predicted = int(confusion[label].sum())
        actual = int(confusion.loc[label].sum())

        precision = tp / predicted if predicted else 0
        recall = tp / actual if actual else 0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0
        )

        class_metrics.append({
            "Outcome": label,
            "Precision": precision,
            "Recall": recall,
            "F1 Score": f1,
            "Support": actual
        })

    classification = pd.DataFrame(class_metrics)

    accuracy = float(
        results["Outcome Correct"].mean()
    )

    baseline = float(
        results["Baseline Correct"].mean()
    )

    summary = {
        "Matches Tested": len(results),
        "Outcome Accuracy": accuracy,
        "Baseline Accuracy": baseline,
        "Accuracy Improvement": accuracy - baseline,
        "Exact Score Accuracy": float(
            results["Score Correct"].mean()
        ),
        "Multiclass Brier Score": (
            sum(brier_scores) / len(brier_scores)
        ),
        "Log Loss": (
            sum(log_losses) / len(log_losses)
        ),
        "Macro F1 Score": float(
            classification["F1 Score"].mean()
        ),
        "Home Goal MAE": float(
            results["Home Goal Error"].mean()
        ),
        "Away Goal MAE": float(
            results["Away Goal Error"].mean()
        )
    }

    return summary, confusion, classification


if __name__ == "__main__":

    data = load_training_data()
    stats = league_statistics(data)

    print("=== PREDICTIVE ANALYTICS ENGINE ===")

    for key, value in stats.items():
        if isinstance(value, float):
            print(f"{key}: {value:.4f}")
        else:
            print(f"{key}: {value}")

    print("Training data successfully loaded")
    print("League scoring statistics calculated")
    print("Prediction engine initialized")
