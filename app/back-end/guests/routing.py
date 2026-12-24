from django.urls import path

from .consumers import GuestConsumer

websocket_urlpatterns = [path("ws/pingpong/guest/", GuestConsumer.as_asgi())]
