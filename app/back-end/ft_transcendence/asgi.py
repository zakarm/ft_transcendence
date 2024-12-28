"""
ASGI config for ft_transcendence project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/asgi/
"""

import os
from importlib import import_module

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ft_transcendence.settings")
# Loads the apps, so it has to run before the imports below, which use models.
django_application = get_asgi_application()

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.routing import ProtocolTypeRouter, URLRouter
from django.contrib.auth.models import AnonymousUser
from django.urls import re_path
from django_channels_jwt_auth_middleware.auth import JWTAuthMiddlewareStack

from blockchain import publisher

from .services import running, runs


class ActiveUsersOnly:
    """The token of a deleted account still looks right until it ends."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if not scope["user"].is_active:
            scope = {**scope, "user": AnonymousUser()}
        return await self.app(scope, receive, send)


class DefaultConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.close()


application = ProtocolTypeRouter(
    {
        "http": django_application,
        "websocket": JWTAuthMiddlewareStack(
            ActiveUsersOnly(
                URLRouter(
                    [
                        address
                        for service in running()
                        for module in service.sockets
                        for address in import_module(module).websocket_urlpatterns
                    ]
                    + [re_path(r"^.*$", DefaultConsumer.as_asgi())]
                )
            )
        ),
    }
)

# Tournaments that ended while the blockchain was out of reach, or just before the last stop.
if runs("games"):
    publisher.wake()
