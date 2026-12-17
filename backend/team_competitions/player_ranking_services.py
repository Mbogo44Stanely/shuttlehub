import re
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from sport.models import Competition
from competition_engine.models import EngineMatch
from .models import (
    TeamTieMatch,
    PlayerRankingConfig,
    PlayerRankingSnapshot,
    default_player_ranking_weights,
)


_SCORE_PATTERN = re.compile(r"(\d+)\s*[-:]\s*(\d+)")


def parse_score_summary(value):
    """Convert '21-17, 18-21, 21-15' into game score pairs."""
    if not value:
        return []

    return [
        (int(a), int(b))
        for a, b in _SCORE_PATTERN.findall(value)
    ]


def _empty_player_row(player):
    return {
        "player": player,
        "matches_played": 0,
        "matches_won": 0,
        "matches_lost": 0,
        "games_won": 0,
        "games_lost": 0,
        "points_scored": 0,
        "points_conceded": 0,
    }


def _record_match(rows, players_a, players_b, winner_side, games):
    players_a = [p for p in players_a if p is not None]
    players_b = [p for p in players_b if p is not None]

    if not players_a or not players_b:
        return

    for player in players_a + players_b:
        if player.pk not in rows:
            rows[player.pk] = _empty_player_row(player)

    for player in players_a:
        rows[player.pk]["matches_played"] += 1
        if winner_side == "A":
            rows[player.pk]["matches_won"] += 1
        else:
            rows[player.pk]["matches_lost"] += 1

    for player in players_b:
        rows[player.pk]["matches_played"] += 1
        if winner_side == "B":
            rows[player.pk]["matches_won"] += 1
        else:
            rows[player.pk]["matches_lost"] += 1

    for score_a, score_b in games:
        if score_a == score_b:
            continue

        for player in players_a:
            if score_a > score_b:
                rows[player.pk]["games_won"] += 1
            else:
                rows[player.pk]["games_lost"] += 1
            rows[player.pk]["points_scored"] += score_a
            rows[player.pk]["points_conceded"] += score_b

        for player in players_b:
            if score_b > score_a:
                rows[player.pk]["games_won"] += 1
            else:
                rows[player.pk]["games_lost"] += 1
            rows[player.pk]["points_scored"] += score_b
            rows[player.pk]["points_conceded"] += score_a


def _collect_team_tie_results(competition, rows):
    matches = (
        TeamTieMatch.objects
        .filter(tie__competition=competition, status="COMPLETED")
        .select_related(
            "player_a1", "player_a2", "player_b1", "player_b2"
        )
    )

    for match in matches:
        games = parse_score_summary(match.score_summary)
        if not games:
            continue

        _record_match(
            rows,
            [match.player_a1, match.player_a2],
            [match.player_b1, match.player_b2],
            match.winner_side,
            games,
        )


def _collect_individual_results(competition, rows):
    matches = (
        EngineMatch.objects
        .filter(
            division__competition=competition,
            status="COMPLETED",
        )
        .select_related(
            "participant_a__entry__player",
            "participant_a__entry__partner",
            "participant_b__entry__player",
            "participant_b__entry__partner",
            "winner",
        )
        .prefetch_related("games")
    )

    for match in matches:
        if not match.participant_a_id or not match.participant_b_id:
            continue

        entry_a = match.participant_a.entry
        entry_b = match.participant_b.entry

        players_a = [entry_a.player, entry_a.partner]
        players_b = [entry_b.player, entry_b.partner]

        games = [
            (game.score_a, game.score_b)
            for game in match.games.all()
        ]

        if not games:
            continue

        winner_side = (
            "A" if match.winner_id == match.participant_a_id else "B"
        )

        _record_match(rows, players_a, players_b, winner_side, games)


def _calculate_score(row, weights):
    game_difference = row["games_won"] - row["games_lost"]
    point_difference = row["points_scored"] - row["points_conceded"]

    played = row["matches_played"]
    percentage = (
        (row["matches_won"] / played) * 100
        if played else 0
    )

    score = (
        row["matches_won"] * float(weights["match_win"])
        + played * float(weights["match_played"])
        + game_difference * float(weights["game_difference"])
        + point_difference * float(weights["point_difference"])
        + percentage * float(weights["win_percentage"])
    )

    return percentage, score


@transaction.atomic
def rebuild_player_rankings(competition, actor=None):
    competition = Competition.objects.select_for_update().get(pk=competition.pk)

    config, _ = PlayerRankingConfig.objects.get_or_create(
        competition=competition,
        defaults={"weights": default_player_ranking_weights()},
    )

    rows = {}
    _collect_team_tie_results(competition, rows)
    _collect_individual_results(competition, rows)

    weights = config.weights
    ranked = []

    for row in rows.values():
        percentage, score = _calculate_score(row, weights)
        row["win_percentage"] = percentage
        row["ranking_score"] = score
        ranked.append(row)

    ranked.sort(
        key=lambda row: (
            row["ranking_score"],
            row["win_percentage"],
            row["matches_won"],
            row["points_scored"] - row["points_conceded"],
            str(row["player"]),
        ),
        reverse=True,
    )

    PlayerRankingSnapshot.objects.filter(
        competition=competition
    ).delete()

    snapshots = []
    for position, row in enumerate(ranked, start=1):
        snapshots.append(
            PlayerRankingSnapshot(
                competition=competition,
                player=row["player"],
                position=position,
                matches_played=row["matches_played"],
                matches_won=row["matches_won"],
                matches_lost=row["matches_lost"],
                games_won=row["games_won"],
                games_lost=row["games_lost"],
                points_scored=row["points_scored"],
                points_conceded=row["points_conceded"],
                win_percentage=Decimal(str(row["win_percentage"])).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                ),
                ranking_score=Decimal(str(row["ranking_score"])).quantize(
                    Decimal("0.001"), rounding=ROUND_HALF_UP
                ),
            )
        )

    PlayerRankingSnapshot.objects.bulk_create(snapshots)

    return list(
        PlayerRankingSnapshot.objects
        .filter(competition=competition)
        .select_related("player")
        .order_by("position")
    )
