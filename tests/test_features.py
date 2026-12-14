import asyncio
import sys
from types import ModuleType, SimpleNamespace

import features
from features import Context
from model import EchoModel, Model, load_model


def test_first_non_none_feature_wins_in_registration_order(monkeypatch):
    monkeypatch.setattr(features, "_registry", [])
    called = []

    @features.feature(r"^ping$")
    async def skip(ctx):
        called.append("skip")

    @features.feature(r"^PING$")
    async def match(ctx):
        called.append("match")
        return "pong"

    @features.feature(r"^ping$")
    async def later(ctx):
        called.append("later")
        return "late"

    assert asyncio.run(features.dispatch(Context(1, 2, None, "PiNg"))) == "pong"
    assert called == ["skip", "match"]


def test_fallback_passes_prompt_and_text_to_model(monkeypatch):
    received = []

    class FakeModel:
        async def reply(self, system, text):
            received.append((system, text))
            return "model reply"

    monkeypatch.setattr(features, "get_config", lambda: SimpleNamespace(bot_name="Assistant"))
    monkeypatch.setattr(features, "_model", FakeModel)
    ctx = Context(1, 2, None, "a question")
    assert asyncio.run(features.dispatch(ctx)) == "model reply"
    (system, text), = received
    assert "You are Assistant" in system
    assert "{bot_name}" not in system
    assert text == ctx.text


def test_load_model_by_path():
    model = load_model("model:EchoModel")
    assert isinstance(model, EchoModel)
    assert asyncio.run(model.reply("system", "echo this")).endswith("echo this")


def test_load_custom_model_from_dotted_module(monkeypatch):
    package = ModuleType("adapters")
    module = ModuleType("adapters.custom")

    class CustomModel(Model):
        async def reply(self, system, text):
            return text

    module.CustomModel = CustomModel
    monkeypatch.setitem(sys.modules, "adapters", package)
    monkeypatch.setitem(sys.modules, "adapters.custom", module)

    assert isinstance(load_model("adapters.custom:CustomModel"), CustomModel)


def test_legacy_adapter_handles_normal_chat(monkeypatch):
    class LegacyModel(Model):
        async def reply(self, system, text):
            return f"Legacy: {text}"

    monkeypatch.setattr(features, "_model", LegacyModel)
    reply = asyncio.run(features.dispatch(Context(1, 2, None, "hello there")))
    assert reply == "Legacy: hello there"
