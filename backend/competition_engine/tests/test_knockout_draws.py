import math
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from sport.models import Season, Competition, CompetitionEntry
from competition_engine.models import CompetitionDivision
from competition_engine.engine import generate_draw, record_result


class KnockoutDrawRegressionTests(TestCase):

    def test_knockout_brackets_from_five_to_ten_entrants(self):
        User = get_user_model()
        today = timezone.localdate()

        for entrant_count in (5, 6, 7, 8, 9, 10):
            with self.subTest(entrants=entrant_count):

                creator = User.objects.create_user(
                    email=f"creator{entrant_count}@example.test",
                    password="test-password"
                )

                season = Season.objects.create(
                    name=f"Test Season {entrant_count}",
                    starts_on=today,
                    ends_on=today + timedelta(days=180)
                )

                competition = Competition.objects.create(
                    name=f"Knockout Test {entrant_count}",
                    season=season,
                    starts_at=timezone.now(),
                    ends_at=timezone.now() + timedelta(days=30),
                    created_by=creator
                )

                division = CompetitionDivision.objects.create(
                    competition=competition,
                    name="Men's Singles",
                    category_key="Men's Singles",
                    format="KNOCKOUT",
                    created_by=creator
                )

                for number in range(entrant_count):
                    player = User.objects.create_user(
                        email=f"player{entrant_count}_{number}@example.test",
                        password="test-password"
                    )
                    CompetitionEntry.objects.create(
                        competition=competition,
                        player=player,
                        entry_status="APPROVED",
                        category="Men's Singles"
                    )

                generate_draw(division, creator)
                division.refresh_from_db()

                bracket_size = 1
                while bracket_size < entrant_count:
                    bracket_size *= 2

                first_round = division.rounds.get(number=1)
                first_matches = list(
                    first_round.matches.order_by("match_number")
                )

                expected_matches = bracket_size // 2
                expected_byes = bracket_size - entrant_count
                expected_played_matches = entrant_count - bracket_size // 2

                self.assertEqual(len(first_matches), expected_matches)

                actual_byes = sum(
                    match.status == "WALKOVER"
                    for match in first_matches
                )
                self.assertEqual(actual_byes, expected_byes)

                actual_scheduled = sum(
                    match.status == "SCHEDULED"
                    for match in first_matches
                )
                self.assertEqual(
                    actual_scheduled,
                    expected_played_matches,
                    "First-round matches with two players should be SCHEDULED."
                )

                self.assertEqual(
                    sum(
                        bool(match.participant_a_id)
                        and bool(match.participant_b_id)
                        for match in first_matches
                    ),
                    expected_played_matches
                )

                self.assertNotEqual(division.status, "COMPLETED")

                # Play each round until the final has been completed.
                rounds = list(division.rounds.order_by("number"))

                for round_obj in rounds:
                    matches = list(
                        round_obj.matches.order_by("match_number")
                    )

                    for match in matches:
                        match.refresh_from_db()

                        if match.status == "WALKOVER":
                            continue

                        self.assertIsNotNone(match.participant_a_id)
                        self.assertIsNotNone(match.participant_b_id)

                        record_result(
                            match,
                            [
                                {"score_a": 21, "score_b": 10},
                                {"score_a": 21, "score_b": 12}
                            ],
                            creator
                        )

                division.refresh_from_db()

                self.assertEqual(
                    division.status,
                    "COMPLETED",
                    f"{entrant_count}-entrant bracket did not complete."
                )

                final_round = division.rounds.order_by("-number").first()
                final_match = final_round.matches.get()

                self.assertEqual(final_match.status, "COMPLETED")
                self.assertIsNotNone(final_match.winner_id)
                self.assertEqual(
                    final_round.matches.filter(winner__isnull=False).count(),
                    1
                )
