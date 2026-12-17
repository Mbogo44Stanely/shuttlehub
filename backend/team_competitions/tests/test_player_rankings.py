from django.test import SimpleTestCase

from team_competitions.player_ranking_services import (
    parse_score_summary,
    _calculate_score,
)


class PlayerRankingServiceTests(SimpleTestCase):
    def test_parse_standard_three_game_score(self):
        self.assertEqual(
            parse_score_summary("21-17, 18-21, 21-15"),
            [(21, 17), (18, 21), (21, 15)],
        )

    def test_parse_empty_score(self):
        self.assertEqual(parse_score_summary(""), [])

    def test_ranking_score_uses_configured_weights(self):
        row = {
            "matches_played": 2,
            "matches_won": 2,
            "games_won": 4,
            "games_lost": 1,
            "points_scored": 90,
            "points_conceded": 70,
        }
        weights = {
            "match_win": 5,
            "match_played": 1,
            "game_difference": 0.25,
            "point_difference": 0.05,
            "win_percentage": 10,
        }

        percentage, score = _calculate_score(row, weights)

        self.assertEqual(percentage, 100)
        self.assertAlmostEqual(score, 1013.75)
