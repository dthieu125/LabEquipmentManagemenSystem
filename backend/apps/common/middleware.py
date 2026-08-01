from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


@database_sync_to_async
def _jwt_user(raw_token: str) -> Any:
    authentication = JWTAuthentication()
    try:
        validated_token = authentication.get_validated_token(raw_token.encode())
        return authentication.get_user(validated_token)
    except (InvalidToken, TokenError):
        return AnonymousUser()


class JWTAuthMiddleware(BaseMiddleware):
    async def __call__(
        self,
        scope: dict[str, Any],
        receive: Callable[..., Awaitable[Any]],
        send: Callable[..., Awaitable[Any]],
    ) -> None:
        query = parse_qs(scope.get("query_string", b"").decode())
        token_values = query.get("token", [])
        if token_values:
            scope["user"] = await _jwt_user(token_values[0])
        await super().__call__(scope, receive, send)
