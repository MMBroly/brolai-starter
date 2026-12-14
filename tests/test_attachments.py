import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import bot
from config import Config
from features import Context
from model import Image


PNG = b"\x89PNG\r\n\x1a\nsample"
JPEG = b"\xff\xd8\xffsample"
WEBP = b"RIFF\x04\x00\x00\x00WEBP"


def attachment(data, size=None):
    return SimpleNamespace(size=len(data) if size is None else size, read=AsyncMock(return_value=data))


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(bot.StarterClient, "user", SimpleNamespace(id=1))
    dispatch = AsyncMock(return_value="received")
    monkeypatch.setattr(bot, "dispatch", dispatch)
    client = bot.StarterClient(Config("", "model:EchoModel", "Bot", frozenset(), False, 200))
    message = SimpleNamespace(
        author=SimpleNamespace(id=2, bot=False, guild_permissions=SimpleNamespace(manage_guild=True)),
        channel=SimpleNamespace(id=3),
        guild=SimpleNamespace(id=4),
        mentions=[SimpleNamespace(id=1)],
        content="<@1> save this",
        reply=AsyncMock(),
    )
    return client, message, dispatch


def test_download_formats_and_manage_server_context(setup):
    client, message, dispatch = setup
    message.attachments = [attachment(PNG), attachment(JPEG), attachment(WEBP)]
    asyncio.run(client.on_message(message))
    dispatch.assert_awaited_once_with(Context(
        2, 3, 4, "save this",
        (Image(PNG, "image/png"), Image(JPEG, "image/jpeg"), Image(WEBP, "image/webp")),
        True,
    ))


def test_too_many_attachments_rejected_before_download(setup):
    client, message, dispatch = setup
    item = attachment(PNG)
    message.attachments = [item] * 6
    asyncio.run(client.on_message(message))
    assert "at most 5 images" in message.reply.await_args.args[0]
    dispatch.assert_not_awaited()
    item.read.assert_not_awaited()


@pytest.mark.parametrize("declared_size", [32, 1])
def test_oversize_rejected(setup, declared_size):
    client, message, dispatch = setup
    client.config = replace(client.config, max_image_bytes=10)
    item = attachment(PNG, declared_size)
    message.attachments = [item]
    asyncio.run(client.on_message(message))
    assert "at most 10 bytes" in message.reply.await_args.args[0]
    dispatch.assert_not_awaited()
    if declared_size > 10:
        item.read.assert_not_awaited()
    else:
        item.read.assert_awaited_once()


def test_other_formats_rejected(setup):
    client, message, dispatch = setup
    message.attachments = [attachment(b"GIF89asample")]
    asyncio.run(client.on_message(message))
    assert "PNG, JPEG, or WebP" in message.reply.await_args.args[0]
    dispatch.assert_not_awaited()
