from django.core.exceptions import ValidationError
from django.db import transaction
from .models import TeamTieMatch

@transaction.atomic
def record_team_tie_match_result(match, winner_side, score_summary="", actor=None):
    if winner_side not in ("A", "B"):
        raise ValidationError("winner_side must be A or B.")
    if match.status == TeamTieMatch.Status.COMPLETED:
        raise ValidationError("This tie match already has a completed result.")
    match.winner_side = winner_side
    match.score_summary = score_summary
    match.status = TeamTieMatch.Status.COMPLETED
    from django.utils import timezone
    match.completed_at = timezone.now()
    match.save()
    match.tie.refresh_result()
    return match
