"""How the services ask each other for something.

    call("games.save_table", user_id=7, ball_color="#ffffff")

runs save_table() of game/operations.py. That is a plain call when this process runs the games service
itself, and otherwise a request to http://games:8000/internal/save_table. Arguments and results are
therefore only what JSON can hold.
"""

import json
import logging
import secrets
from importlib import import_module

import requests
from django.conf import settings
from django.http import JsonResponse
from django.utils.asyncio import async_unsafe
from django.utils.translation import gettext_lazy
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework.exceptions import APIException

from .services import CURRENT, SERVICES, runs

logger = logging.getLogger(__name__)

# To connect, and then for the answer.
TIMEOUT = (2, 10)


class ServiceDown(APIException):
    """Views that don't catch it answer with this status and text."""

    status_code = 503
    default_detail = gettext_lazy(
        "A part of the game can't be reached right now. Try again in a minute."
    )


def operation(function):
    """Lets the other services call this function."""
    function.is_operation = True
    return function


def find_operation(service, name):
    module = SERVICES[service].operations
    function = module and getattr(import_module(module), name, None)
    return function if getattr(function, "is_operation", False) else None


# It waits for the answer, which must never happen on the event loop that moves the matches.
@async_unsafe
def call(address, **arguments):
    """Returns what the operation returns, or raises ServiceDown."""
    service, name = address.split(".")
    if runs(service):
        return find_operation(service, name)(**arguments)
    try:
        response = requests.post(
            f"http://{service}:8000/internal/{name}",
            json=arguments,
            headers={"Authorization": f"Bearer {settings.INTERNAL_TOKEN}"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        return response.json()["result"]
    except requests.RequestException as error:
        logger.warning("%s could not ask for %s: %s", CURRENT, address, error)
        raise ServiceDown from error


def tell(address, **arguments):
    """For what the caller can do without, such as a notification: a service that is down is ignored."""
    try:
        call(address, **arguments)
    except ServiceDown:
        pass


@async_unsafe
def check_running(*services):
    """Raises ServiceDown if one can't be reached. For before a change that takes several of them."""
    for service in services:
        if runs(service):
            continue
        try:
            requests.get(f"http://{service}:8000/api/health", timeout=TIMEOUT).raise_for_status()
        except requests.RequestException as error:
            logger.warning("%s could not reach %s: %s", CURRENT, service, error)
            raise ServiceDown from error


@csrf_exempt
@require_POST
def answer(request, name):
    """The other end of call(). Nginx doesn't send visitors here, and they don't have the token."""
    expected = f"Bearer {settings.INTERNAL_TOKEN}".encode()
    given = request.headers.get("Authorization", "").encode()
    if not settings.INTERNAL_TOKEN or not secrets.compare_digest(given, expected):
        return JsonResponse({"error": ["Unauthorized"]}, status=401)
    function = find_operation(CURRENT, name)
    if function is None:
        return JsonResponse({"error": ["Not found"]}, status=404)
    return JsonResponse({"result": function(**json.loads(request.body))})
