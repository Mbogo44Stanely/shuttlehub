import re
from functools import cmp_to_key

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    CampusTeam,
    CompetitionPool,
    PoolTeam,
    TeamTie,
    TeamTieMatch,
    CampusTournamentConfig,
    CampusRankingSnapshot,
)


def _pool_table(pool):
    entries = list(
        PoolTeam.objects.filter(pool=pool).select_related(
            "team", "team__university"
        )
    )

    stats = {
        entry.team_id: {
            "entry": entry,
            "wins": 0,
            "losses": 0,
            "difference": 0,
            "head_to_head": {},
        }
        for entry in entries
    }

    ties = TeamTie.objects.filter(
        pool=pool,
        status=TeamTie.Status.COMPLETED,
    ).select_related("team_a", "team_b")

    for tie in ties:
        if tie.team_a_id not in stats or tie.team_b_id not in stats:
            continue

        a = stats[tie.team_a_id]
        b = stats[tie.team_b_id]

        a["difference"] += tie.wins_a - tie.wins_b
        b["difference"] += tie.wins_b - tie.wins_a

        if tie.winner_id == tie.team_a_id:
            a["wins"] += 1
            b["losses"] += 1
            a["head_to_head"][tie.team_b_id] = 1
            b["head_to_head"][tie.team_a_id] = 0
        elif tie.winner_id == tie.team_b_id:
            b["wins"] += 1
            a["losses"] += 1
            b["head_to_head"][tie.team_a_id] = 1
            a["head_to_head"][tie.team_b_id] = 0

    def compare(left, right):
        a = stats[left.team_id]
        b = stats[right.team_id]

        if a["wins"] != b["wins"]:
            return -1 if a["wins"] > b["wins"] else 1

        # Direct result is used when exactly two teams are tied.
        if len(entries) >= 2:
            h2h_a = a["head_to_head"].get(right.team_id)
            h2h_b = b["head_to_head"].get(left.team_id)
            if h2h_a is not None and h2h_b is not None and h2h_a != h2h_b:
                return -1 if h2h_a > h2h_b else 1

        if a["difference"] != b["difference"]:
            return -1 if a["difference"] > b["difference"] else 1

        name_a = left.team.university.name.lower()
        name_b = right.team.university.name.lower()
        return (name_a > name_b) - (name_a < name_b)

    entries.sort(key=cmp_to_key(compare))

    for position, entry in enumerate(entries, start=1):
        entry.pool_position = position
        entry.save(update_fields=["pool_position"])

    return [
        {
            "position": position,
            "team_id": str(entry.team_id),
            "team": entry.team.name,
            "university": entry.team.university.name,
            "ties_won": stats[entry.team_id]["wins"],
            "ties_lost": stats[entry.team_id]["losses"],
            "tie_difference": stats[entry.team_id]["difference"],
        }
        for position, entry in enumerate(entries, start=1)
    ]


def get_competition_pool_tables(competition):
    pools = CompetitionPool.objects.filter(
        competition=competition,
        stage=CompetitionPool.Stage.GROUP,
    )

    return {
        pool.code: {
            "pool": pool.name,
            "standings": _pool_table(pool),
        }
        for pool in pools
    }


@transaction.atomic
def generate_knockout_qualification(config):
    config = CampusTournamentConfig.objects.select_for_update().get(
        pk=config.pk
    )

    if not config.pools_generated:
        raise ValidationError("Generate the tournament pools first.")

    existing = TeamTie.objects.filter(
        competition=config.competition,
        pool__isnull=True,
    ).exclude(stage_name__startswith="Pool")

    if existing.exists():
        raise ValidationError(
            "Knockout ties already exist. Qualification cannot be generated twice."
        )

    tables = get_competition_pool_tables(config.competition)
    count = CampusTeam.objects.filter(
        competition=config.competition,
        status=CampusTeam.Status.ACTIVE,
    ).filter(
        gender__in=[config.gender, "OPEN"]
    ).count() if config.gender != "OPEN" else CampusTeam.objects.filter(
        competition=config.competition,
        status=CampusTeam.Status.ACTIVE,
    ).count()

    if count not in (7, 8, 9, 10):
        raise ValidationError(
            "Automatic KUSF knockout qualification is available for 7–10 teams."
        )

    if "A" not in tables or "B" not in tables:
        raise ValidationError("Both Pool A and Pool B must exist.")

    a = tables["A"]["standings"]
    b = tables["B"]["standings"]

    required = 2 if count == 7 else 4
    if len(a) < required or len(b) < required:
        raise ValidationError(
            "The pools do not contain enough teams for the documented qualification format."
        )

    def team(pool_table, position):
        return CampusTeam.objects.get(pk=pool_table[position - 1]["team_id"])

    if count == 7:
        pairings = [
            ("Semi-final 1", team(a, 1), team(b, 2)),
            ("Semi-final 2", team(b, 1), team(a, 2)),
        ]
        round_name = "SEMI_FINALS"
        knockout_round = 2

    elif count == 8:
        pairings = [
            ("Quarter-final 1", team(a, 1), team(b, 4)),
            ("Quarter-final 2", team(a, 2), team(b, 3)),
            ("Quarter-final 3", team(b, 1), team(a, 4)),
            ("Quarter-final 4", team(b, 2), team(a, 3)),
        ]
        round_name = "QUARTER_FINALS"
        knockout_round = 1
        knockout_round = 1

    else:
        # Exact KUSF 9–10 team quarter-final pairings.
        pairings = [
            ("Quarter-final 1", team(a, 1), team(b, 4)),
            ("Quarter-final 2", team(b, 2), team(a, 3)),
            ("Quarter-final 3", team(a, 2), team(b, 3)),
            ("Quarter-final 4", team(b, 1), team(a, 4)),
        ]
        round_name = "QUARTER_FINALS"

    created = []
    for bracket_position, (stage, team_a, team_b) in enumerate(pairings, start=1):
        tie = TeamTie.objects.create(
            competition=config.competition,
            stage_name=stage,
            team_a=team_a,
            team_b=team_b,
            knockout_round=knockout_round,
            bracket_position=bracket_position,
        )
        created.append({
            "id": str(tie.pk),
            "stage": stage,
            "team_a": team_a.name,
            "team_b": team_b.name,
        })

    return {
        "round": round_name,
        "matches_created": len(created),
        "matches": created,
        "note": (
            "The next knockout round is generated automatically "
            "when every tie in the current round has a winner."
        ),
    }


def _score_totals(match):
    """Read game scores from summaries such as '21-18, 19-21, 21-16'."""
    text = match.score_summary or ""
    pairs = re.findall(r"(\d+)\s*[-:]\s*(\d+)", text)

    games_a = games_b = points_a = points_b = 0

    for raw_a, raw_b in pairs:
        score_a, score_b = int(raw_a), int(raw_b)
        points_a += score_a
        points_b += score_b

        if score_a > score_b:
            games_a += 1
        elif score_b > score_a:
            games_b += 1

    return games_a, games_b, points_a, points_b


@transaction.atomic
def create_campus_ranking_snapshots(config):
    config = CampusTournamentConfig.objects.select_for_update().get(
        pk=config.pk
    )

    if config.competition.status != "COMPLETED":
        raise ValidationError(
            "Mark the competition completed before publishing final campus rankings."
        )

    unfinished = TeamTie.objects.filter(
        competition=config.competition,
    ).exclude(
        status__in=[
            TeamTie.Status.COMPLETED,
            TeamTie.Status.CANCELLED,
        ]
    )

    if unfinished.exists():
        raise ValidationError(
            "Every team tie must be completed or cancelled before rankings are published."
        )

    teams = list(
        CampusTeam.objects.filter(
            competition=config.competition,
            status=CampusTeam.Status.ACTIVE,
        ).select_related("university")
    )

    stats = {
        team.pk: {
            "team": team,
            "ties_played": 0,
            "tie_wins": 0,
            "tie_losses": 0,
            "matches_won": 0,
            "matches_lost": 0,
            "games_for": 0,
            "games_against": 0,
            "points_for": 0,
            "points_against": 0,
        }
        for team in teams
    }

    ties = TeamTie.objects.filter(
        competition=config.competition,
        status=TeamTie.Status.COMPLETED,
    ).prefetch_related("matches")

    for tie in ties:
        if tie.team_a_id not in stats or tie.team_b_id not in stats:
            continue

        a, b = stats[tie.team_a_id], stats[tie.team_b_id]
        a["ties_played"] += 1
        b["ties_played"] += 1

        if tie.winner_id == tie.team_a_id:
            a["tie_wins"] += 1
            b["tie_losses"] += 1
        elif tie.winner_id == tie.team_b_id:
            b["tie_wins"] += 1
            a["tie_losses"] += 1

        for match in tie.matches.filter(
            status__in=[
                TeamTieMatch.Status.COMPLETED,
                TeamTieMatch.Status.WALKOVER,
            ]
        ):
            if match.winner_side == "A":
                a["matches_won"] += 1
                b["matches_lost"] += 1
            elif match.winner_side == "B":
                b["matches_won"] += 1
                a["matches_lost"] += 1

            ga, gb, pa, pb = _score_totals(match)
            a["games_for"] += ga
            a["games_against"] += gb
            b["games_for"] += gb
            b["games_against"] += ga
            a["points_for"] += pa
            a["points_against"] += pb
            b["points_for"] += pb
            b["points_against"] += pa

    breaker_order = config.tie_breakers or [
        "tie_wins", "head_to_head", "tie_difference"
    ]

    def ranking_key(item):
        team_id, row = item
        values = []
        for breaker in breaker_order:
            if breaker == "tie_wins":
                values.append(row["tie_wins"])
            elif breaker == "tie_difference":
                values.append(row["tie_wins"] - row["tie_losses"])
            elif breaker == "head_to_head":
                # Used as a stable secondary measure where direct results
                # have already influenced pool qualification.
                values.append(row["matches_won"] - row["matches_lost"])
        values.extend([
            row["games_for"] - row["games_against"],
            row["points_for"] - row["points_against"],
            row["team"].university.name.lower(),
        ])
        return tuple(
            -value if isinstance(value, int) else value
            for value in values
        )

    ranked = sorted(stats.items(), key=ranking_key)

    # Replace this tournament's current snapshot atomically.
    CampusRankingSnapshot.objects.filter(config=config).delete()

    snapshots = []
    points_map = config.placement_points or {}

    for position, (team_id, row) in enumerate(ranked, start=1):
        snapshots.append(
            CampusRankingSnapshot(
                config=config,
                team=row["team"],
                position=position,
                placement_points=int(
                    points_map.get(str(position), 0)
                ),
                ties_played=row["ties_played"],
                tie_wins=row["tie_wins"],
                tie_losses=row["tie_losses"],
                matches_won=row["matches_won"],
                matches_lost=row["matches_lost"],
                games_for=row["games_for"],
                games_against=row["games_against"],
                points_for=row["points_for"],
                points_against=row["points_against"],
            )
        )

    CampusRankingSnapshot.objects.bulk_create(snapshots)

    return [
        {
            "position": item.position,
            "team": item.team.name,
            "university": item.team.university.name,
            "placement_points": item.placement_points,
            "ties_played": item.ties_played,
            "tie_wins": item.tie_wins,
            "tie_losses": item.tie_losses,
            "matches_won": item.matches_won,
            "matches_lost": item.matches_lost,
            "games_for": item.games_for,
            "games_against": item.games_against,
            "points_for": item.points_for,
            "points_against": item.points_against,
        }
        for item in snapshots
    ]
