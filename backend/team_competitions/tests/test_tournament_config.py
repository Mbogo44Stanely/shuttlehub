from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.organisations.models import Organisation
from sport.models import Competition, Season

from team_competitions.models import (
    CampusTeam,
    CampusTournamentConfig,
    CampusRankingSnapshot,
)


User = get_user_model()


class CampusTournamentConfigurationTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            email="phase5-admin@example.test",
            password="TestPassword123!",
        )

        today = date.today()

        cls.season = Season.objects.create(
            name="Phase 5 Test Season",
            starts_on=today,
            ends_on=today + timedelta(days=300),
        )

        cls.university_a = Organisation.objects.create(
            name="Phase 5 University A",
            slug="phase5-university-a",
            organisation_type="UNIVERSITY",
            status="ACTIVE",
        )

        cls.university_b = Organisation.objects.create(
            name="Phase 5 University B",
            slug="phase5-university-b",
            organisation_type="UNIVERSITY",
            status="ACTIVE",
        )

    def create_competition(self, name, start_offset, end_offset):
        now = timezone.now()

        return Competition.objects.create(
            name=name,
            season=self.season,
            starts_at=now + timedelta(days=start_offset),
            ends_at=now + timedelta(days=end_offset),
            created_by=self.admin,
        )

    def create_team(self, competition, university, gender="MEN"):
        return CampusTeam.objects.create(
            competition=competition,
            university=university,
            name=f"{university.name} {gender}",
            gender=gender,
            status="ACTIVE",
        )

    def test_configuration_uses_editable_provisional_points(self):
        competition = self.create_competition(
            "Men Leg A",
            10,
            12,
        )

        config = CampusTournamentConfig.objects.create(
            competition=competition,
            gender="MEN",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        self.assertEqual(
            config.placement_points,
            {"1": 3, "2": 2, "3": 1},
        )

        config.placement_points = {
            "1": 10,
            "2": 7,
            "3": 5,
        }
        config.save()

        config.refresh_from_db()

        self.assertEqual(config.placement_points["1"], 10)
        self.assertEqual(config.placement_points["2"], 7)

    def test_previous_tournament_can_be_used_for_seeding(self):
        previous_competition = self.create_competition(
            "Men Leg A",
            1,
            3,
        )

        current_competition = self.create_competition(
            "Men Leg B",
            20,
            22,
        )

        previous = CampusTournamentConfig.objects.create(
            competition=previous_competition,
            gender="MEN",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        current = CampusTournamentConfig.objects.create(
            competition=current_competition,
            gender="MEN",
            leg="LEG_B",
            academic_year="2026/2027",
            previous_config=previous,
            created_by=self.admin,
        )

        self.assertEqual(current.previous_config, previous)

    def test_previous_tournament_gender_must_match(self):
        previous_competition = self.create_competition(
            "Ladies Leg A",
            1,
            3,
        )

        current_competition = self.create_competition(
            "Men Leg B",
            20,
            22,
        )

        previous = CampusTournamentConfig.objects.create(
            competition=previous_competition,
            gender="LADIES",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        with self.assertRaises(ValidationError):
            CampusTournamentConfig.objects.create(
                competition=current_competition,
                gender="MEN",
                leg="LEG_B",
                academic_year="2026/2027",
                previous_config=previous,
                created_by=self.admin,
            )

    def test_previous_tournament_must_finish_first(self):
        previous_competition = self.create_competition(
            "Previous Competition",
            20,
            25,
        )

        current_competition = self.create_competition(
            "Current Competition",
            10,
            15,
        )

        previous = CampusTournamentConfig.objects.create(
            competition=previous_competition,
            gender="MEN",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        with self.assertRaises(ValidationError):
            CampusTournamentConfig.objects.create(
                competition=current_competition,
                gender="MEN",
                leg="LEG_B",
                academic_year="2026/2027",
                previous_config=previous,
                created_by=self.admin,
            )

    def test_invalid_placement_points_are_rejected(self):
        competition = self.create_competition(
            "Invalid Points Competition",
            30,
            32,
        )

        with self.assertRaises(ValidationError):
            CampusTournamentConfig.objects.create(
                competition=competition,
                gender="MEN",
                leg="LEG_A",
                academic_year="2026/2027",
                placement_points={
                    "1": -5,
                    "2": 2,
                },
                created_by=self.admin,
            )

    def test_ranking_snapshot_records_campus_position(self):
        competition = self.create_competition(
            "Ranking Snapshot Competition",
            40,
            42,
        )

        config = CampusTournamentConfig.objects.create(
            competition=competition,
            gender="MEN",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        team = self.create_team(
            competition,
            self.university_a,
        )

        ranking = CampusRankingSnapshot.objects.create(
            config=config,
            team=team,
            position=1,
            placement_points=3,
            ties_played=3,
            tie_wins=2,
            tie_losses=1,
            matches_won=5,
            matches_lost=2,
        )

        self.assertEqual(ranking.position, 1)
        self.assertEqual(ranking.placement_points, 3)
        self.assertEqual(ranking.tie_difference, 1)
        self.assertEqual(ranking.match_difference, 3)

    def test_ranking_cannot_use_team_from_another_competition(self):
        competition_a = self.create_competition(
            "Ranking Competition A",
            50,
            52,
        )

        competition_b = self.create_competition(
            "Ranking Competition B",
            60,
            62,
        )

        config = CampusTournamentConfig.objects.create(
            competition=competition_a,
            gender="MEN",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        team = self.create_team(
            competition_b,
            self.university_b,
        )

        with self.assertRaises(ValidationError):
            CampusRankingSnapshot.objects.create(
                config=config,
                team=team,
                position=1,
                placement_points=3,
            )

    def test_ranking_gender_must_match_configuration(self):
        competition = self.create_competition(
            "Gender Validation Competition",
            70,
            72,
        )

        config = CampusTournamentConfig.objects.create(
            competition=competition,
            gender="MEN",
            leg="LEG_A",
            academic_year="2026/2027",
            created_by=self.admin,
        )

        ladies_team = self.create_team(
            competition,
            self.university_a,
            gender="LADIES",
        )

        with self.assertRaises(ValidationError):
            CampusRankingSnapshot.objects.create(
                config=config,
                team=ladies_team,
                position=1,
                placement_points=3,
            )
