from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    CampusTeam,
    CompetitionPool,
    PoolTeam,
    CampusTournamentConfig,
    CampusRankingSnapshot,
)


def _eligible_teams(config):
    teams = CampusTeam.objects.filter(
        competition=config.competition,
        status=CampusTeam.Status.ACTIVE,
    ).select_related("university")

    if config.gender != "OPEN":
        teams = teams.filter(gender__in=[config.gender, "OPEN"])

    return list(teams)


def get_campus_seeds(config):
    """
    Rank current campus teams using the previous tournament's
    final snapshots. New campuses are placed after ranked campuses.
    """
    teams = _eligible_teams(config)

    previous_positions = {}

    if config.previous_config_id:
        snapshots = CampusRankingSnapshot.objects.filter(
            config=config.previous_config
        ).select_related("team__university").order_by("position")

        for snapshot in snapshots:
            previous_positions[snapshot.team.university_id] = snapshot.position

    teams.sort(
        key=lambda team: (
            previous_positions.get(team.university_id) is None,
            previous_positions.get(team.university_id, 10**9),
            team.university.name.lower(),
        )
    )

    return [
        {
            "seed": index,
            "team_id": str(team.pk),
            "team": team.name,
            "university": team.university.name,
            "previous_position": previous_positions.get(team.university_id),
        }
        for index, team in enumerate(teams, start=1)
    ]


def _pool_codes(team_count):
    if team_count == 7:
        return [("Pool A", "A"), ("Pool B", "B")]
    if team_count == 8:
        return [("Pool A", "A"), ("Pool B", "B")]
    if team_count in (9, 10):
        return [("Pool A", "A"), ("Pool B", "B")]

    raise ValidationError(
        "Automatic KUSF pool allocation is currently defined for 7–10 teams. "
        "For 11–13 teams, configure and confirm the three-pool and Pool D "
        "qualification rules before generating pools."
    )


@transaction.atomic
def generate_campus_pools(config, actor=None):
    config = CampusTournamentConfig.objects.select_for_update().get(pk=config.pk)

    if config.pools_generated:
        raise ValidationError("Pools have already been generated for this tournament.")

    if config.seeding_locked:
        raise ValidationError("Seeding is locked for this tournament.")

    teams = _eligible_teams(config)
    count = len(teams)

    if count < 4:
        raise ValidationError("At least four active campus teams are required.")

    seeds = get_campus_seeds(config)

    # Four to six teams use a straight league, not pools.
    if 4 <= count <= 6:
        config.seeding_locked = True
        config.pools_generated = True
        config.save(update_fields=[
            "seeding_locked", "pools_generated", "updated_at"
        ])

        return {
            "format": "STRAIGHT_LEAGUE",
            "team_count": count,
            "seeds": seeds,
            "pools": [],
            "message": "Teams are seeded for a straight league. No pools were created.",
        }

    pool_definitions = _pool_codes(count)

    # Resolve teams in seed order.
    team_by_id = {str(team.pk): team for team in teams}
    ordered_teams = [team_by_id[item["team_id"]] for item in seeds]

    allocations = {"A": [], "B": []}

    if count in (9, 10):
        # KUSF alternating seed allocation:
        # A = 1,3,5,7,9; B = 2,4,6,8,10.
        for index, team in enumerate(ordered_teams):
            code = "A" if index % 2 == 0 else "B"
            allocations[code].append((index + 1, team))
    else:
        # Balanced snake allocation for the 7- and 8-team formats.
        pattern = ["A", "B", "B", "A"]
        for index, team in enumerate(ordered_teams):
            code = pattern[index % len(pattern)]
            allocations[code].append((index + 1, team))

    created_pools = []

    for name, code in pool_definitions:
        pool = CompetitionPool.objects.create(
            competition=config.competition,
            name=name,
            code=code,
            stage=CompetitionPool.Stage.GROUP,
            sort_order=1 if code == "A" else 2,
        )

        entries = allocations[code]
        for seed, team in entries:
            PoolTeam.objects.create(
                pool=pool,
                team=team,
                seed=seed,
            )

        created_pools.append({
            "id": str(pool.pk),
            "name": pool.name,
            "code": pool.code,
            "teams": [
                {
                    "seed": seed,
                    "team_id": str(team.pk),
                    "team": team.name,
                    "university": team.university.name,
                }
                for seed, team in entries
            ],
        })

    config.seeding_locked = True
    config.pools_generated = True
    config.save(update_fields=[
        "seeding_locked", "pools_generated", "updated_at"
    ])

    return {
        "format": "KUSF_POOLS",
        "team_count": count,
        "seeds": seeds,
        "pools": created_pools,
        "qualification_note": (
            "Seven teams: top two from each pool advance to semi-finals."
            if count == 7 else
            "Eight teams: pool stage followed by quarter-finals, "
            "semi-finals and final."
            if count == 8 else
            "Nine or ten teams: use the configured KUSF quarter-final "
            "pairings after pool standings are final."
        ),
    }
