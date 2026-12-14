from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
import re

from config import get_config
from model import Image, Model, load_model


@dataclass(frozen=True)
class Context:
    user_id: int
    channel_id: int
    guild_id: int | None
    text: str
    images: tuple[Image, ...] = ()
    is_admin: bool = False


Handler = Callable[[Context], Awaitable[str | None]]
_registry: list[tuple[re.Pattern[str], Handler]] = []


def feature(regex: str) -> Callable[[Handler], Handler]:
    pattern = re.compile(regex, re.IGNORECASE)

    def register(handler: Handler) -> Handler:
        _registry.append((pattern, handler))
        return handler

    return register


@cache
def _model() -> Model:
    return load_model(get_config().model)


async def dispatch(ctx: Context) -> str:
    for pattern, handler in _registry:
        if pattern.search(ctx.text):
            reply = await handler(ctx)
            if reply is not None:
                return reply

    system = Path(__file__).with_name("system_prompt.txt").read_text(encoding="utf-8")
    system = system.replace("{bot_name}", get_config().bot_name)
    if ctx.images:
        return await _model().reply(system, ctx.text, images=ctx.images)
    return await _model().reply(system, ctx.text)


@feature(r"^ping$")
async def ping(ctx: Context) -> str:
    return "pong"


# Import built-in handlers after the feature API is defined.
import leaderboard
