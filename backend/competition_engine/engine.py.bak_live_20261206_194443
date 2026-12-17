import math
import random
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import (CompetitionDivision, DrawParticipant, CompetitionRound,
                     EngineMatch, GameScore, CompetitionEvent)

def _entry_is_doubles(entry):
    return bool(entry.partner_id)

def approved_entries(division):
    qs = division.competition.entries.filter(
        entry_status="APPROVED", category=division.category_key
    ).select_related("player", "partner")
    return list(qs)

def _log(division, actor, event_type, description, metadata=None):
    CompetitionEvent.objects.create(
        competition=division.competition, division=division, actor=actor,
        event_type=event_type, description=description, metadata=metadata or {}
    )

def _round_name(total_rounds, round_number):
    remaining = total_rounds - round_number
    if remaining == 0: return "Final"
    if remaining == 1: return "Semi-final"
    if remaining == 2: return "Quarter-final"
    return f"Round {round_number}"

@transaction.atomic
def generate_draw(division, actor):
    division = CompetitionDivision.objects.select_for_update().get(pk=division.pk)
    if division.draw_locked or division.status != "SETUP":
        raise ValidationError("A draw already exists or this division is no longer in setup.")
    entries = approved_entries(division)
    if len(entries) < 2:
        raise ValidationError("At least two approved entries are required in this category.")
    # Avoid generating malformed doubles draws.
    if any(_entry_is_doubles(e) for e in entries) and not all(_entry_is_doubles(e) for e in entries):
        raise ValidationError("Singles and doubles entries cannot share one division.")
    participants = []
    for position, entry in enumerate(entries, start=1):
        participants.append(DrawParticipant.objects.create(
            division=division, entry=entry, draw_position=position
        ))

    if division.format == "ROUND_ROBIN":
        rnd = CompetitionRound.objects.create(division=division, number=1, name="Round Robin")
        match_no = 1
        for i in range(len(participants)):
            for j in range(i + 1, len(participants)):
                EngineMatch.objects.create(
                    division=division, round=rnd, match_number=match_no,
                    slot_number=match_no, participant_a=participants[i],
                    participant_b=participants[j], status="SCHEDULED"
                )
                match_no += 1
    else:
        size = 1
        while size < len(participants):
            size *= 2
        total_rounds = int(math.log2(size))
        rounds = []
        for r in range(1, total_rounds + 1):
            count = size // (2 ** r)
            rounds.append(CompetitionRound.objects.create(
                division=division, number=r, name=_round_name(total_rounds, r)
            ))
            for m in range(1, count + 1):
                EngineMatch.objects.create(
                    division=division, round=rounds[-1], match_number=m,
                    slot_number=m, status="WAITING"
                )
        # Randomised draw with correctly distributed byes.
        random.SystemRandom().shuffle(participants)
        first_round = rounds[0]
        first_round_matches = list(first_round.matches.order_by('match_number'))
        full_match_count = len(participants) - len(first_round_matches)

        # First allocate two participants to every match that must be played.
        for idx in range(full_match_count):
            match = first_round_matches[idx]
            match.participant_a = participants[idx * 2]
            match.participant_b = participants[idx * 2 + 1]
            match.status = "SCHEDULED"
            match.save(update_fields=[
                'participant_a',
                'participant_b',
                'status',
            ])

        # Remaining participants receive individual bye slots.
        bye_participants = participants[full_match_count * 2:]
        for offset, participant in enumerate(bye_participants):
            match = first_round_matches[full_match_count + offset]
            match.participant_a = participant
            match.save(update_fields=['participant_a'])

        # Advance first-round byes, but never auto-close an unfinished
        # next-round match while its other feeder is still unresolved.
        for match in first_round_matches:
            if bool(match.participant_a_id) != bool(match.participant_b_id):
                winner = match.participant_a or match.participant_b
                match.winner = winner
                match.status = 'WALKOVER'
                match.completed_at = timezone.now()
                match.save(update_fields=['winner', 'status', 'completed_at'])
                _advance_knockout_winner(match, winner)
        if total_rounds == 1:
            first_round.is_complete = all(m.status in ["COMPLETED", "WALKOVER"] for m in first_round.matches.all())
            first_round.save(update_fields=["is_complete"])

    division.draw_locked = True
    division.status = "DRAWN"
    division.save(update_fields=["draw_locked", "status"])
    _log(division, actor, "DRAW_GENERATED", f"Generated {division.get_format_display()} draw with {len(entries)} entries.", {"entry_count": len(entries), "format": division.format})
    return division

def _advance_knockout_winner(match, winner):
    next_round = match.division.rounds.filter(number=match.round.number + 1).first()
    if not next_round:
        _refresh_round_completion(match.round)
        return
    next_match_number = (match.match_number + 1) // 2
    target = next_round.matches.get(match_number=next_match_number)
    if match.match_number % 2:
        target.participant_a = winner
    else:
        target.participant_b = winner
    if target.participant_a_id and target.participant_b_id:
        target.status = "SCHEDULED"
    target.save(update_fields=["participant_a", "participant_b", "status"])
    _refresh_round_completion(match.round)

def _refresh_round_completion(round_obj):
    if not round_obj: return
    if not round_obj.matches.exclude(status__in=["COMPLETED", "WALKOVER", "CANCELLED"]).exists():
        round_obj.is_complete = True
        round_obj.save(update_fields=["is_complete"])
        if round_obj.division.rounds.filter(number__gt=round_obj.number).exists():
            round_obj.division.status = "IN_PROGRESS"
            round_obj.division.save(update_fields=["status"])
        elif round_obj.matches.filter(winner__isnull=False).count() == 1:
            round_obj.division.status = "COMPLETED"
            round_obj.division.save(update_fields=["status"])

def validate_games(division, games):
    if not isinstance(games, list) or not games:
        raise ValidationError({"games": "Provide a non-empty list of game scores."})
    wins_a = wins_b = 0
    required_wins = division.best_of // 2 + 1
    cleaned = []
    if len(games) > division.best_of:
        raise ValidationError("Too many games for this division's best-of format.")
    for number, game in enumerate(games, start=1):
        try:
            a, b = int(game["score_a"]), int(game["score_b"])
        except (KeyError, TypeError, ValueError):
            raise ValidationError({"games": "Each game needs integer score_a and score_b values."})
        if a < 0 or b < 0 or a == b:
            raise ValidationError(f"Game {number}: scores must be non-negative and cannot be tied.")
        high, low = max(a, b), min(a, b)
        if high > division.cap_points:
            raise ValidationError(f"Game {number}: score exceeds the configured cap.")
        if high < division.points_to_win or (high < division.cap_points and high - low < division.win_by):
            raise ValidationError(f"Game {number}: a game must reach {division.points_to_win} and be won by {division.win_by}, unless the cap is reached.")
        side = "A" if a > b else "B"
        wins_a += side == "A"
        wins_b += side == "B"
        cleaned.append((number, a, b, side))
        if wins_a == required_wins or wins_b == required_wins:
            if number != len(games):
                raise ValidationError("Do not submit games after the match has already been decided.")
            break
    if max(wins_a, wins_b) != required_wins:
        raise ValidationError(f"The match must produce {required_wins} game wins for one side.")
    return cleaned, ("A" if wins_a > wins_b else "B")

@transaction.atomic
def record_result(match, games, actor):
    match = EngineMatch.objects.select_for_update().select_related("division", "participant_a", "participant_b").get(pk=match.pk)
    if match.division.format == "ROUND_ROBIN" or match.division.format == "KNOCKOUT":
        pass
    if match.status in ["COMPLETED", "WALKOVER", "CANCELLED"]:
        raise ValidationError("This match is already closed.")
    if not match.participant_a_id or not match.participant_b_id:
        raise ValidationError("Both sides must be known before recording a result.")
    cleaned, winner_side = validate_games(match.division, games)
    match.games.all().delete()
    for number, a, b, side in cleaned:
        GameScore.objects.create(match=match, game_number=number, score_a=a, score_b=b, winner_side=side)
    winner = match.participant_a if winner_side == "A" else match.participant_b
    match.winner = winner
    match.status = "COMPLETED"
    match.completed_at = timezone.now()
    match.result_recorded_by = actor
    match.save(update_fields=["winner", "status", "completed_at", "result_recorded_by"])
    if match.division.format == "KNOCKOUT":
        _advance_knockout_winner(match, winner)
    else:
        _refresh_round_completion(match.round)
        if not match.division.matches.exclude(status="COMPLETED").exists():
            match.division.status = "COMPLETED"
            match.division.save(update_fields=["status"])
    _log(match.division, actor, "RESULT_RECORDED", f"Result recorded for {match.label}.", {"match_id": str(match.pk), "winner": winner.display_name})
    return match

def round_robin_standings(division):
    rows = {}
    for participant in division.participants.select_related("entry__player", "entry__partner"):
        rows[participant.pk] = {"participant": participant, "played": 0, "won": 0, "lost": 0, "games_for": 0, "games_against": 0, "points_for": 0, "points_against": 0}
    for match in division.matches.filter(status="COMPLETED").prefetch_related("games"):
        a, b = rows.get(match.participant_a_id), rows.get(match.participant_b_id)
        if not a or not b: continue
        a["played"] += 1; b["played"] += 1
        winner = a if match.winner_id == match.participant_a_id else b
        loser = b if winner is a else a
        winner["won"] += 1; loser["lost"] += 1
        for game in match.games.all():
            a["games_for"] += game.score_a; a["games_against"] += game.score_b
            b["games_for"] += game.score_b; b["games_against"] += game.score_a
            a["points_for"] += game.score_a; a["points_against"] += game.score_b
            b["points_for"] += game.score_b; b["points_against"] += game.score_a
    result = list(rows.values())
    result.sort(key=lambda r: (r["won"], r["games_for"]-r["games_against"], r["points_for"]-r["points_against"]), reverse=True)
    return result
