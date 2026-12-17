from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from config.asgi import application
from sport.models import Season, Competition, CompetitionEntry
from competition_engine.models import CompetitionDivision
from competition_engine.engine import generate_draw
from competition_engine.live_scoring import start_live_match, award_live_point
from competition_engine.views import broadcast_live_state


@database_sync_to_async
def start_match_async(match_id, actor):
    return start_live_match(match_id, actor)


@database_sync_to_async
def award_and_broadcast_async(match_id, side, actor):
    state = award_live_point(match_id, side, actor)
    broadcast_live_state(state)
    return state.version


@override_settings(ALLOWED_HOSTS=["localhost", "127.0.0.1", "testserver"])
class LiveWebSocketTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        User = get_user_model()
        today = timezone.localdate()

        self.actor = User.objects.create_user(
            email="ws-umpire@example.test",
            password="test-password",
        )

        season = Season.objects.create(
            name="WebSocket Test Season",
            starts_on=today,
            ends_on=today + timedelta(days=180),
        )

        competition = Competition.objects.create(
            name="WebSocket Test Competition",
            season=season,
            starts_at=timezone.now(),
            ends_at=timezone.now() + timedelta(days=30),
            created_by=self.actor,
        )

        division = CompetitionDivision.objects.create(
            competition=competition,
            name="Men's Singles",
            category_key="Men's Singles",
            format="KNOCKOUT",
            created_by=self.actor,
        )

        for number in range(2):
            player = User.objects.create_user(
                email=f"ws-player-{number}@example.test",
                password="test-password",
            )

            CompetitionEntry.objects.create(
                competition=competition,
                player=player,
                entry_status="APPROVED",
                category="Men's Singles",
            )

        generate_draw(division, self.actor)

        self.match = division.matches.get()
        self.path = (
            f"/ws/competition-engine/matches/{self.match.pk}/live/"
        )

    async def connect_spectator(self):
        communicator = WebsocketCommunicator(
            application,
            self.path,
            headers=[
                (b"host", b"localhost"),
                (b"origin", b"http://localhost"),
            ],
        )

        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        return communicator

    def test_spectator_receives_initial_snapshot(self):
        async_to_sync(self._test_initial_snapshot)()

    async def _test_initial_snapshot(self):
        await start_match_async(self.match.pk, self.actor)
        communicator = await self.connect_spectator()

        try:
            snapshot = await communicator.receive_json_from(timeout=5)

            self.assertEqual(snapshot["match_id"], str(self.match.pk))
            self.assertEqual(snapshot["status"], "LIVE")
            self.assertEqual(snapshot["score_a"], 0)
            self.assertEqual(snapshot["score_b"], 0)
        finally:
            await communicator.disconnect()

    def test_new_point_is_broadcast_to_spectator(self):
        async_to_sync(self._test_point_broadcast)()

    async def _test_point_broadcast(self):
        await start_match_async(self.match.pk, self.actor)
        communicator = await self.connect_spectator()

        try:
            initial = await communicator.receive_json_from(timeout=5)
            self.assertEqual(initial["version"], 1)

            await award_and_broadcast_async(
                self.match.pk,
                "A",
                self.actor,
            )

            update = await communicator.receive_json_from(timeout=5)

            self.assertEqual(update["score_a"], 1)
            self.assertEqual(update["score_b"], 0)
            self.assertEqual(update["version"], 2)
        finally:
            await communicator.disconnect()

    def test_reconnect_receives_latest_persisted_snapshot(self):
        async_to_sync(self._test_reconnection)()

    async def _test_reconnection(self):
        await start_match_async(self.match.pk, self.actor)

        await award_and_broadcast_async(
            self.match.pk,
            "B",
            self.actor,
        )

        communicator = await self.connect_spectator()

        try:
            snapshot = await communicator.receive_json_from(timeout=5)

            self.assertEqual(snapshot["score_a"], 0)
            self.assertEqual(snapshot["score_b"], 1)
            self.assertEqual(snapshot["version"], 2)
        finally:
            await communicator.disconnect()
