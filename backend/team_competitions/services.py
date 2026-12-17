from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import TeamTie, TeamTieMatch


FINISHED_MATCH_STATUSES = (
    TeamTieMatch.Status.COMPLETED,
    TeamTieMatch.Status.WALKOVER,
)


@transaction.atomic
def record_team_tie_match_result(
    match,
    winner_side,
    score_summary="",
    actor=None,
    walkover=False,
):
    if winner_side not in ("A", "B"):
        raise ValidationError("winner_side must be A or B.")

    if not isinstance(score_summary, str):
        raise ValidationError("score_summary must be text.")

    if len(score_summary) > 160:
        raise ValidationError("score_summary cannot exceed 160 characters.")

    tie = TeamTie.objects.select_for_update().get(pk=match.tie_id)
    match = TeamTieMatch.objects.select_for_update().get(pk=match.pk)

    if tie.status in (TeamTie.Status.COMPLETED, TeamTie.Status.CANCELLED):
        raise ValidationError("This campus tie is already closed.")

    if match.status != TeamTieMatch.Status.PENDING:
        raise ValidationError("Only a pending match can receive a result.")

    if walkover and score_summary.strip():
        raise ValidationError("A walkover must not contain a match score.")

    if match.match_type == TeamTieMatch.Type.SINGLES_2:
        singles_1 = tie.matches.filter(
            match_type=TeamTieMatch.Type.SINGLES_1
        ).first()

        if not singles_1 or singles_1.status not in FINISHED_MATCH_STATUSES:
            raise ValidationError("Singles 1 must finish before Singles 2.")

    if match.match_type == TeamTieMatch.Type.DOUBLES:
        singles = list(
            tie.matches.filter(
                match_type__in=[
                    TeamTieMatch.Type.SINGLES_1,
                    TeamTieMatch.Type.SINGLES_2,
                ]
            )
        )

        if len(singles) != 2 or any(
            item.status not in FINISHED_MATCH_STATUSES for item in singles
        ):
            raise ValidationError(
                "Both singles matches must finish before doubles."
            )

        wins_a = sum(1 for item in singles if item.winner_side == "A")
        wins_b = sum(1 for item in singles if item.winner_side == "B")

        if (wins_a, wins_b) != (1, 1):
            raise ValidationError("Doubles is only eligible at 1-1.")

    match.winner_side = winner_side
    match.score_summary = "" if walkover else score_summary.strip()
    match.status = (
        TeamTieMatch.Status.WALKOVER
        if walkover
        else TeamTieMatch.Status.COMPLETED
    )
    match.completed_at = timezone.now()
    match.save()

    tie.refresh_result()

    if tie.knockout_round and tie.status == TeamTie.Status.COMPLETED:
        from .knockout_progression import advance_knockout_round
        advance_knockout_round(tie)

    return match
