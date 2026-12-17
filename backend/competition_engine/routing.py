from django.urls import path

from .consumers import LiveMatchConsumer

websocket_urlpatterns = [
    path(
        "ws/competition-engine/matches/<uuid:match_id>/live/",
        LiveMatchConsumer.as_asgi(),
        name="ws-live-match",
    ),
]
