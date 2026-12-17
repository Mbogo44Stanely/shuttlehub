from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from sport.models import Season, Competition, CompetitionEntry
from competition_engine.models import (
    CompetitionDivision,
    LiveMatchState,
    LiveScoreEvent,
    GameScore,
)
from competition_engine.engine import generate_draw
from competition_engine.live_scoring import (
    start_live_match,
    award_live_point,
)


class LiveScoringTests(TestCase):
    def setUp(self):
        User = get_user_model()
        today = timezone.localdate()

        self.actor = User.objects.create_user(
            email="live-umpire@example.test",
            password="test-password",
        )

        season = Season.objects.create(
            name="Live Scoring Test Season",
            starts_on=today,
            ends_on=today + timedelta(days=180),
        )

        competition = Competition.objects.create(
            name="Live Scoring Test Competition",
            season=season,
            starts_at=timezone.now(),
            ends_at=timezone.now() + timedelta(days=30),
            created_by=self.actor,
        )

        self.division = CompetitionDivision.objects.create(
            competition=competition,
            name="Men's Singles",
            category_key="Men's Singles",
            format="KNOCKOUT",
            created_by=self.actor,
        )

        for number in range(2):
            player = User.objects.create_user(
                email=f"live-player-{number}@example.test",
                password="test-password",
            )
            CompetitionEntry.objects.create(
                competition=competition,
                player=player,
                entry_status="APPROVED",
                category="Men's Singles",
            )

        generate_draw(self.division, self.actor)
        self.match = self.division.matches.get()

    def test_live_match_completes_and_persists_final_scores(self):
        state = start_live_match(self.match.pk, self.actor)

        self.assertEqual(state.status, "LIVE")

        # Side A wins the first game, then wins the second game.
        for _ in range(21):
            state = award_live_point(self.match.pk, "A", self.actor)

        self.assertEqual(state.games_a, 1)
        self.assertEqual(state.current_game, 2)

        for _ in range(21):
            state = award_live_point(self.match.pk, "A", self.actor)

        state.refresh_from_db()
        self.match.refresh_from_db()

        self.assertEqual(state.status, "COMPLETED")
        self.assertEqual(state.games_a, 2)
        self.assertEqual(state.completed_games, [
            {"score_a": 21, "score_b": 0},
            {"score_a": 21, "score_b": 0},
        ])

        self.assertEqual(state.score_a, 0)
        self.assertEqual(state.score_b, 0)
        self.assertEqual(self.match.status, "COMPLETED")
        self.assertEqual(self.match.winner_id, self.match.participant_a_id)

        self.assertEqual(
            list(
                self.match.games.order_by("game_number").values_list(
                    "score_a", "score_b"
                )
            ),
            [(21, 0), (21, 0)],
        )
        self.assertEqual(GameScore.objects.filter(match=self.match).count(), 2)

        final_event = LiveScoreEvent.objects.filter(
            state=state
        ).order_by("-sequence").first()

        self.assertEqual(final_event.score_a, 21)
        self.assertEqual(final_event.score_b, 0)
        self.assertEqual(final_event.sequence, state.version)

    def test_invalid_side_is_rejected(self):
        start_live_match(self.match.pk, self.actor)

        with self.assertRaises(ValidationError):
            award_live_point(self.match.pk, "C", self.actor)

    def test_point_cannot_be_awarded_before_match_starts(self):
        with self.assertRaises(ValidationError):
            award_live_point(self.match.pk, "A", self.actor)
