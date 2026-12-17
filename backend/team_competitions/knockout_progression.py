from django.core.exceptions import ValidationError
from django.db import transaction

from sport.models import Competition
from .models import TeamTie


@transaction.atomic
def advance_knockout_round(completed_tie):
    """
    Create the next knockout round once every tie in the current
    round is complete. Safe to call repeatedly.
    """
    if not completed_tie.knockout_round:
        return []

    # Serialize progression for this competition.
    Competition.objects.select_for_update().get(
        pk=completed_tie.competition_id
    )

    round_number = completed_tie.knockout_round

    # The final has no subsequent round.
    if round_number >= 3:
        return []

    expected_source_count = {
        1: 4,  # Four quarter-finals produce two semi-finals.
        2: 2,  # Two semi-finals produce one final.
    }.get(round_number)

    if expected_source_count is None:
        raise ValidationError("Unsupported knockout round.")

    source_ties = list(
        TeamTie.objects.select_for_update()
        .filter(
            competition_id=completed_tie.competition_id,
            knockout_round=round_number,
        )
        .select_related("winner")
        .order_by("bracket_position")
    )

    if len(source_ties) != expected_source_count:
        return []

    if any(
        tie.status != TeamTie.Status.COMPLETED or not tie.winner_id
        for tie in source_ties
    ):
        return []

    positions = [tie.bracket_position for tie in source_ties]
    if positions != list(range(1, expected_source_count + 1)):
        raise ValidationError("Knockout bracket positions are incomplete or invalid.")

    next_round = round_number + 1
    pairings = []
    for index in range(0, len(source_ties), 2):
        pairings.append((
            source_ties[index].winner,
            source_ties[index + 1].winner,
        ))

    existing = list(
        TeamTie.objects.filter(
            competition_id=completed_tie.competition_id,
            knockout_round=next_round,
        ).order_by("bracket_position")
    )

    if existing:
        if len(existing) != len(pairings):
            raise ValidationError(
                "The next knockout round already exists but is incomplete."
            )

        for position, (tie, pairing) in enumerate(zip(existing, pairings), start=1):
            if (
                tie.bracket_position != position
                or tie.team_a_id != pairing[0].pk
                or tie.team_b_id != pairing[1].pk
            ):
                raise ValidationError(
                    "The existing knockout round does not match the completed results."
                )
        return existing

    stage_label = "Semi-final" if next_round == 2 else "Final"
    created = []

    for position, (winner_a, winner_b) in enumerate(pairings, start=1):
        if winner_a.pk == winner_b.pk:
            raise ValidationError("A team cannot play itself in a knockout tie.")

        stage_name = (
            f"{stage_label} {position}"
            if next_round == 2
            else stage_label
        )

        created.append(
            TeamTie.objects.create(
                competition_id=completed_tie.competition_id,
                stage_name=stage_name,
                team_a=winner_a,
                team_b=winner_b,
                knockout_round=next_round,
                bracket_position=position,
            )
        )

    return created
