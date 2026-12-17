from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import EngineMatch, LiveMatchState, LiveScoreEvent
from .engine import record_result


def _event(state, event_type, actor, score_a=None, score_b=None):
    LiveScoreEvent.objects.create(
        state=state,
        sequence=state.version,
        event_type=event_type,
        game_number=state.current_game,
        score_a=state.score_a if score_a is None else score_a,
        score_b=state.score_b if score_b is None else score_b,
        games_a=state.games_a,
        games_b=state.games_b,
        server_side=state.server_side,
        actor=actor,
    )


@transaction.atomic
def start_live_match(match_id, actor):
    match = EngineMatch.objects.select_for_update().select_related(
        "division", "participant_a", "participant_b"
    ).get(pk=match_id)

    if not match.participant_a_id or not match.participant_b_id:
        raise ValidationError("Both participants must be assigned before starting.")

    if match.status in ("COMPLETED", "WALKOVER", "CANCELLED"):
        raise ValidationError("This match is already closed.")

    state, created = LiveMatchState.objects.select_for_update().get_or_create(
        match=match
    )

    if state.status == "COMPLETED":
        raise ValidationError("This live match is already completed.")

    if state.status == "LIVE":
        return state

    state.status = "LIVE"
    if not state.started_at:
        state.started_at = timezone.now()
    state.version += 1
    state.save()
    match.status = "LIVE"
    match.save(update_fields=["status"])
    _event(state, LiveScoreEvent.EventType.STARTED, actor)
    return state


@transaction.atomic
def award_live_point(match_id, side, actor):
    if side not in ("A", "B"):
        raise ValidationError({"side": "Side must be A or B."})

    match = EngineMatch.objects.select_for_update().select_related(
        "division", "participant_a", "participant_b"
    ).get(pk=match_id)

    state = LiveMatchState.objects.select_for_update().filter(
        match=match
    ).first()

    if not state or state.status != "LIVE":
        raise ValidationError("The match is not currently live.")

    if match.status in ("COMPLETED", "WALKOVER", "CANCELLED"):
        raise ValidationError("This match is already closed.")

    if side == "A":
        state.score_a += 1
    else:
        state.score_b += 1

    # Preserve the rally result before a completed game resets the live score.
    event_score_a = state.score_a
    event_score_b = state.score_b

    # In standard rally scoring, the side winning a rally serves next.
    state.server_side = side

    division = match.division
    high = max(state.score_a, state.score_b)
    low = min(state.score_a, state.score_b)

    game_finished = (
        high >= division.points_to_win
        and (
            high - low >= division.win_by
            or high >= division.cap_points
        )
    )

    if game_finished:
        game = {
            "score_a": state.score_a,
            "score_b": state.score_b,
        }
        state.completed_games.append(game)

        if state.score_a > state.score_b:
            state.games_a += 1
        else:
            state.games_b += 1

        state.score_a = 0
        state.score_b = 0

        required_wins = division.best_of // 2 + 1
        match_finished = (
            state.games_a >= required_wins
            or state.games_b >= required_wins
        )

        if match_finished:
            state.status = "COMPLETED"
        else:
            state.current_game += 1

    else:
        match_finished = False

    state.version += 1
    state.save()

    event_type = (
        LiveScoreEvent.EventType.POINT_A
        if side == "A"
        else LiveScoreEvent.EventType.POINT_B
    )
    _event(
        state,
        event_type,
        actor,
        score_a=event_score_a,
        score_b=event_score_b,
    )

    if match_finished:
        record_result(match, state.completed_games, actor)

    return state
