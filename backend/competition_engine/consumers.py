import logging
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.shortcuts import get_object_or_404

from .models import EngineMatch, LiveMatchState

logger = logging.getLogger(__name__)


def live_group_name(match_id):
    return f"live_match_{str(match_id).replace('-', '')}"


@database_sync_to_async
def get_live_snapshot(match_id):
    match = get_object_or_404(
        EngineMatch.objects.select_related(
            "division", "participant_a", "participant_b"
        ),
        pk=match_id,
    )

    state = (
        LiveMatchState.objects.select_related(
            "match__division",
            "match__participant_a",
            "match__participant_b",
        )
        .filter(match=match)
        .first()
    )

    if state is None:
        return {
            "match_id": str(match.pk),
            "status": "NOT_STARTED",
            "match_status": match.status,
        }

    return {
        "match_id": str(match.pk),
        "status": state.status,
        "match_status": match.status,
        "division": match.division.name,
        "match_label": match.label,
        "side_a": (
            match.participant_a.display_name
            if match.participant_a_id else None
        ),
        "side_b": (
            match.participant_b.display_name
            if match.participant_b_id else None
        ),
        "current_game": state.current_game,
        "score_a": state.score_a,
        "score_b": state.score_b,
        "games_a": state.games_a,
        "games_b": state.games_b,
        "server_side": state.server_side,
        "completed_games": state.completed_games,
        "version": state.version,
        "updated_at": state.updated_at.isoformat(),
    }


class LiveMatchConsumer(AsyncJsonWebsocketConsumer):
    """
    Read-only spectator WebSocket.
    Actual scoring remains on protected REST endpoints.
    """

    async def connect(self):
        self.match_id = self.scope["url_route"]["kwargs"]["match_id"]
        self.group_name = live_group_name(self.match_id)

        try:
            await self.channel_layer.group_add(
                self.group_name,
                self.channel_name,
            )
            snapshot = await get_live_snapshot(self.match_id)
        except Exception:
            logger.exception(
                "Live WebSocket connection failed for match %s",
                self.match_id,
            )
            await self.close(code=1011)
            return

        await self.accept()
        await self.send_json(snapshot)

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name,
            )

    async def live_score_update(self, event):
        await self.send_json(event["payload"])
