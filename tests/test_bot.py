import asyncio
from dataclasses import replace
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import bot
from config import Config
from features import Context


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(bot.StarterClient, "user", SimpleNamespace(id=1))
    config = Config("", "model:EchoModel", "Bot", frozenset(), False, 4)
    return bot.StarterClient(config)


@pytest.fixture
def message():
    return SimpleNamespace(
        author=SimpleNamespace(id=2, bot=False),
        channel=SimpleNamespace(id=2),
        guild=SimpleNamespace(id=2),
        mentions=[SimpleNamespace(id=1)],
        content="<@1> PING extra",
        reply=AsyncMock(),
    )


def test_strip_mention():
    assert bot.strip_mention("  <@1> ping <@!1> <@2>  ", 1) == "ping  <@2>"


def test_input_cap_and_context(client, message, monkeypatch):
    dispatch = AsyncMock(return_value="pong")
    monkeypatch.setattr(bot, "dispatch", dispatch)

    asyncio.run(client.on_message(message))

    dispatch.assert_awaited_once_with(Context(2, 2, 2, "PING"))
    assert message.reply.await_args.args == ("pong",)
    assert message.reply.await_args.kwargs["allowed_mentions"].to_dict() == {"parse": []}


def test_handler_exception_logs_and_replies(client, message, monkeypatch, caplog):
    monkeypatch.setattr(bot, "dispatch", AsyncMock(side_effect=RuntimeError("test failure")))

    with caplog.at_level(logging.ERROR):
        asyncio.run(client.on_message(message))

    assert message.reply.await_args.args == ("Something went wrong.",)
    assert message.reply.await_args.kwargs["allowed_mentions"].to_dict() == {"parse": []}
    assert "test failure" in caplog.text


@pytest.mark.parametrize("reason", ["no mention", "mention without tag", "bot", "guild", "dm"])
def test_ignores_ineligible_messages(client, message, monkeypatch, reason):
    dispatch = AsyncMock()
    monkeypatch.setattr(bot, "dispatch", dispatch)
    if reason == "no mention":
        message.mentions = []
    elif reason == "mention without tag":
        message.content = "ping"
    elif reason == "bot":
        message.author.bot = True
    elif reason == "guild":
        client.config = replace(client.config, allowed_guild_ids=frozenset({1}))
    else:
        message.guild = None

    asyncio.run(client.on_message(message))

    dispatch.assert_not_awaited()
    message.reply.assert_not_awaited()


def test_enabled_dm_replies_to_mention(client, message, monkeypatch):
    message.guild = None
    client.config = replace(client.config, dms_enabled=True)
    dispatch = AsyncMock(return_value="pong")
    monkeypatch.setattr(bot, "dispatch", dispatch)

    asyncio.run(client.on_message(message))

    dispatch.assert_awaited_once_with(Context(2, 2, None, "PING"))
    message.reply.assert_awaited_once()
