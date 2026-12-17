from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.organisations.models import Organisation
from sport.models import Competition, Season

from team_competitions.models import (
    CampusTeam,
    TeamRosterMember,
    TeamTie,
    TeamTieMatch,
)
from team_competitions.services import record_team_tie_match_result


User = get_user_model()


class TeamTieWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="admin@example.test",
            password="TestPassword123!",
        )

        cls.season = Season.objects.create(
            name="Test Season",
            starts_on=date.today(),
            ends_on=date.today() + timedelta(days=120),
            is_active=True,
        )

        now = timezone.now()

        cls.competition = Competition.objects.create(
            name="Test University Championship",
            season=cls.season,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=30),
            created_by=cls.admin,
        )

        cls.university_a = Organisation.objects.create(
            name="University A",
            slug="university-a-test",
            organisation_type="UNIVERSITY",
            status="ACTIVE",
        )

        cls.university_b = Organisation.objects.create(
            name="University B",
            slug="university-b-test",
            organisation_type="UNIVERSITY",
            status="ACTIVE",
        )

        cls.team_a = CampusTeam.objects.create(
            competition=cls.competition,
            university=cls.university_a,
            name="University A Men",
            gender="MEN",
            status="ACTIVE",
        )

        cls.team_b = CampusTeam.objects.create(
            competition=cls.competition,
            university=cls.university_b,
            name="University B Men",
            gender="MEN",
            status="ACTIVE",
        )

        cls.players_a = []
        cls.players_b = []

        for index in range(1, 4):
            player_a = User.objects.create_user(
                email=f"player-a{index}@example.test",
                password="TestPassword123!",
            )
            player_b = User.objects.create_user(
                email=f"player-b{index}@example.test",
                password="TestPassword123!",
            )

            TeamRosterMember.objects.create(
                team=cls.team_a,
                player=player_a,
                role="PLAYER",
                is_active=True,
            )
            TeamRosterMember.objects.create(
                team=cls.team_b,
                player=player_b,
                role="PLAYER",
                is_active=True,
            )

            cls.players_a.append(player_a)
            cls.players_b.append(player_b)

    def setUp(self):
        self.tie = TeamTie.objects.create(
            competition=self.competition,
            stage_name="Pool A",
            team_a=self.team_a,
            team_b=self.team_b,
        )

    def create_singles(self):
        singles_1 = TeamTieMatch.objects.create(
            tie=self.tie,
            order=1,
            match_type="SINGLES_1",
            player_a1=self.players_a[0],
            player_b1=self.players_b[0],
        )

        singles_2 = TeamTieMatch.objects.create(
            tie=self.tie,
            order=2,
            match_type="SINGLES_2",
            player_a1=self.players_a[1],
            player_b1=self.players_b[1],
        )

        return singles_1, singles_2

    def create_doubles(self):
        return TeamTieMatch.objects.create(
            tie=self.tie,
            order=3,
            match_type="DOUBLES",
            player_a1=self.players_a[0],
            player_a2=self.players_a[2],
            player_b1=self.players_b[0],
            player_b2=self.players_b[2],
        )

    def test_singles_two_cannot_finish_before_singles_one(self):
        singles_1, singles_2 = self.create_singles()

        with self.assertRaises(ValidationError):
            record_team_tie_match_result(
                singles_2,
                winner_side="A",
            )

        singles_2.refresh_from_db()
        self.assertEqual(singles_2.status, "PENDING")

    def test_doubles_requires_both_singles_and_one_each(self):
        singles_1, singles_2 = self.create_singles()
        doubles = self.create_doubles()

        record_team_tie_match_result(
            singles_1,
            winner_side="A",
        )

        with self.assertRaises(ValidationError):
            record_team_tie_match_result(
                doubles,
                winner_side="A",
            )

        record_team_tie_match_result(
            singles_2,
            winner_side="B",
        )

        self.tie.refresh_from_db()
        self.assertEqual(self.tie.wins_a, 1)
        self.assertEqual(self.tie.wins_b, 1)

        record_team_tie_match_result(
            doubles,
            winner_side="A",
            score_summary="21-18, 19-21, 21-16",
        )

        self.tie.refresh_from_db()
        self.assertEqual(self.tie.wins_a, 2)
        self.assertEqual(self.tie.wins_b, 1)
        self.assertEqual(self.tie.winner, self.team_a)
        self.assertEqual(self.tie.status, "COMPLETED")

    def test_doubles_cannot_pair_the_two_singles_players(self):
        self.create_singles()

        invalid_doubles = TeamTieMatch(
            tie=self.tie,
            order=3,
            match_type="DOUBLES",
            player_a1=self.players_a[0],
            player_a2=self.players_a[1],
            player_b1=self.players_b[0],
            player_b2=self.players_b[2],
        )

        with self.assertRaises(ValidationError):
            invalid_doubles.save()

    def test_doubles_can_reuse_one_singles_player_with_third_player(self):
        self.create_singles()

        valid_doubles = self.create_doubles()

        self.assertIsNotNone(valid_doubles.pk)
        self.assertEqual(valid_doubles.player_a1, self.players_a[0])
        self.assertEqual(valid_doubles.player_a2, self.players_a[2])

    def test_walkover_counts_towards_campus_tie_only(self):
        singles_1, _ = self.create_singles()

        record_team_tie_match_result(
            singles_1,
            winner_side="A",
            walkover=True,
        )

        singles_1.refresh_from_db()
        self.tie.refresh_from_db()

        self.assertEqual(singles_1.status, "WALKOVER")
        self.assertEqual(self.tie.wins_a, 1)
        self.assertEqual(self.tie.wins_b, 0)
        self.assertEqual(self.tie.status, "IN_PROGRESS")

    def test_cancelled_tie_does_not_reopen_after_refresh(self):
        singles_1, _ = self.create_singles()

        record_team_tie_match_result(
            singles_1,
            winner_side="A",
        )

        self.tie.refresh_from_db()
        self.tie.status = "CANCELLED"
        self.tie.save(update_fields=["status"])

        self.tie.refresh_result()
        self.tie.refresh_from_db()

        self.assertEqual(self.tie.status, "CANCELLED")
        self.assertIsNone(self.tie.winner)
        self.assertEqual(self.tie.wins_a, 1)

    def test_campus_tie_is_completed_at_two_wins(self):
        singles_1, singles_2 = self.create_singles()
        doubles = self.create_doubles()

        record_team_tie_match_result(
            singles_1,
            winner_side="A",
            score_summary="21-15, 21-17",
        )

        record_team_tie_match_result(
            singles_2,
            winner_side="B",
            score_summary="18-21, 17-21",
        )

        record_team_tie_match_result(
            doubles,
            winner_side="A",
            score_summary="21-19, 21-16",
        )

        self.tie.refresh_from_db()

        self.assertEqual(self.tie.wins_a, 2)
        self.assertEqual(self.tie.wins_b, 1)
        self.assertEqual(self.tie.winner, self.team_a)
        self.assertEqual(self.tie.status, "COMPLETED")

        self.assertEqual(
            self.tie.matches.filter(status="COMPLETED").count(),
            3,
        )

    def test_cannot_record_another_result_after_tie_is_completed(self):
        singles_1, singles_2 = self.create_singles()
        doubles = self.create_doubles()

        record_team_tie_match_result(singles_1, winner_side="A")
        record_team_tie_match_result(singles_2, winner_side="A")

        with self.assertRaises(ValidationError):
            record_team_tie_match_result(
                doubles,
                winner_side="B",
            )
