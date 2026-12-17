from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.organisations.models import Organisation
from sport.models import Competition, Season
from team_competitions.models import CampusTeam, TeamTie
from team_competitions.knockout_progression import advance_knockout_round


User = get_user_model()


class KnockoutProgressionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="knockout-admin@example.test",
            password="TestPassword123!",
        )
        today = date.today()
        season = Season.objects.create(
            name="Knockout Progression Test Season",
            starts_on=today,
            ends_on=today + timedelta(days=120),
        )
        now = timezone.now()
        cls.competition = Competition.objects.create(
            name="Knockout Progression Test",
            season=season,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=30),
            created_by=cls.user,
        )

        cls.teams = []
        for index in range(1, 9):
            university = Organisation.objects.create(
                name=f"Knockout University {index}",
                slug=f"knockout-university-{index}",
                organisation_type="UNIVERSITY",
                status="ACTIVE",
            )
            cls.teams.append(
                CampusTeam.objects.create(
                    competition=cls.competition,
                    university=university,
                    name=f"University {index} Men",
                    gender="MEN",
                    status="ACTIVE",
                )
            )

    def make_completed_tie(self, team_a, team_b, round_number, position):
        return TeamTie.objects.create(
            competition=self.competition,
            stage_name=f"Round {round_number} Tie {position}",
            team_a=team_a,
            team_b=team_b,
            status=TeamTie.Status.COMPLETED,
            winner=team_a,
            wins_a=2,
            wins_b=0,
            knockout_round=round_number,
            bracket_position=position,
        )

    def test_four_quarter_finals_generate_two_semifinals(self):
        for index in range(4):
            self.make_completed_tie(
                self.teams[index * 2],
                self.teams[index * 2 + 1],
                1,
                index + 1,
            )

        created = advance_knockout_round(
            TeamTie.objects.get(knockout_round=1, bracket_position=4)
        )

        self.assertEqual(len(created), 2)
        self.assertEqual(
            list(
                TeamTie.objects.filter(
                    competition=self.competition,
                    knockout_round=2,
                ).order_by("bracket_position").values_list(
                    "team_a_id", "team_b_id"
                )
            ),
            [
                (self.teams[0].pk, self.teams[2].pk),
                (self.teams[4].pk, self.teams[6].pk),
            ],
        )

    def test_two_semifinals_generate_one_final(self):
        self.make_completed_tie(self.teams[0], self.teams[1], 2, 1)
        self.make_completed_tie(self.teams[2], self.teams[3], 2, 2)

        semifinal = TeamTie.objects.get(
            competition=self.competition,
            knockout_round=2,
            bracket_position=2,
        )
        created = advance_knockout_round(semifinal)

        self.assertEqual(len(created), 1)
        final = created[0]
        self.assertEqual(final.knockout_round, 3)
        self.assertEqual(final.bracket_position, 1)
        self.assertEqual(final.stage_name, "Final")
        self.assertEqual(final.team_a, self.teams[0])
        self.assertEqual(final.team_b, self.teams[2])

    def test_seven_team_format_can_advance_from_semifinals(self):
        self.make_completed_tie(self.teams[0], self.teams[1], 2, 1)
        self.make_completed_tie(self.teams[2], self.teams[3], 2, 2)

        semifinal = TeamTie.objects.get(
            competition=self.competition,
            knockout_round=2,
            bracket_position=1,
        )
        created = advance_knockout_round(semifinal)

        self.assertEqual(len(created), 1)
        self.assertEqual(created[0].knockout_round, 3)

    def test_incomplete_round_does_not_generate_next_round(self):
        self.make_completed_tie(self.teams[0], self.teams[1], 2, 1)
        pending = TeamTie.objects.create(
            competition=self.competition,
            stage_name="Semi-final 2",
            team_a=self.teams[2],
            team_b=self.teams[3],
            knockout_round=2,
            bracket_position=2,
        )

        created = advance_knockout_round(pending)

        self.assertEqual(created, [])
        self.assertFalse(
            TeamTie.objects.filter(
                competition=self.competition,
                knockout_round=3,
            ).exists()
        )

    def test_progression_is_idempotent(self):
        self.make_completed_tie(self.teams[0], self.teams[1], 2, 1)
        self.make_completed_tie(self.teams[2], self.teams[3], 2, 2)
        semifinal = TeamTie.objects.get(
            competition=self.competition,
            knockout_round=2,
            bracket_position=1,
        )

        first = advance_knockout_round(semifinal)
        second = advance_knockout_round(semifinal)

        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 1)
        self.assertEqual(
            TeamTie.objects.filter(
                competition=self.competition,
                knockout_round=3,
            ).count(),
            1,
        )
