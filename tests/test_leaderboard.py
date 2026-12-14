import asyncio
import json
from types import SimpleNamespace

import pytest

import features
import leaderboard
from features import Context, dispatch
from model import EchoModel, Image, Model


IMAGE = Image(b"first screenshot", "image/png")
SECOND = Image(b"second screenshot", "image/jpeg")


def results(*rows):
    return json.dumps({"rows": [{"name": name, "score": score} for name, score in rows]})


class FakeModel(Model):
    def __init__(self):
        self.outputs = iter(())
        self.images = []

    async def reply(self, system, text, images=()):
        if not images:
            return "normal chat"
        assert '"rows"' in system
        self.images.extend(images)
        return next(self.outputs)


@pytest.fixture
def model(monkeypatch, tmp_path):
    monkeypatch.setattr(leaderboard, "get_config", lambda: SimpleNamespace(
        db_path=str(tmp_path / "test.db")
    ))
    fake = FakeModel()
    monkeypatch.setattr(features, "_model", lambda: fake)
    return fake


def ask(text, *, user=1, guild=2, images=(), admin=False):
    return asyncio.run(dispatch(Context(user, 3, guild, text, images, admin)))


def test_save_show_and_deduplicate_upload(model):
    model.outputs = iter([
        results(("Player One", "12,345"), ("Player Two", "2.5k"), ("Unreadable", "?")),
        results(("player  one", "1.2k"), ("A Player", "12,345"), ("Player Two", "2.5k")),
    ])
    reply = ask("AdD ReSuLtS FoR Weekly 2-Open", images=(IMAGE, SECOND))
    assert reply == 'Saved results to "weekly 2-open" (3 names). Skipped rows: 1.'
    assert model.images == [IMAGE, SECOND]
    lines = ask("show WEEKLY 2-OPEN leaderboard top 2").splitlines()
    assert lines[0].startswith('Leaderboard "weekly 2-open" (last updated ')
    assert lines[0].endswith(" UTC)")
    assert lines[1:] == ["1. A Player, 12,345", "1. Player One, 12,345"]
    assert "3. Player Two, 2,500" in ask("show weekly 2-open leaderboard")


@pytest.mark.parametrize("name", ["x" * 31, "invalid!", "invalid_name"])
def test_invalid_board_names(model, name):
    assert ask(f"show {name} leaderboard") == "normal chat"
    assert ask(f"save results to {name}") == "normal chat"


def test_best_score_undo_and_guild_isolation(model):
    model.outputs = iter([
        results(("Same Name", "73"), ("Other", "3")),
        results(("same name", "90")),
        results(("same  name", "80")),
    ])
    ask("save this", user=1, images=(IMAGE,))
    ask("save results", user=2, images=(IMAGE,))
    ask("save results", user=1, images=(IMAGE,))
    assert "1. same name, 90" in ask("leaderboard")
    assert "empty" in ask("leaderboard", guild=4)
    assert "no uploads" in ask("undo", user=3)
    assert "no uploads" in ask("undo", guild=4)
    assert "Undid" in ask("undo")
    assert "1. same name, 90" in ask("leaderboard")
    assert "Undid" in ask("undo my last upload", user=2)
    assert "1. Same Name, 73" in ask("leaderboard")
    assert "2. Other, 3" in ask("leaderboard")


def test_clear_permissions_and_board_scope(model):
    model.outputs = iter([results(("Player", "4"))] * 3)
    ask("save this", images=(IMAGE,))
    ask("save this to Week-2", images=(IMAGE,))
    ask("save this", guild=4, images=(IMAGE,))
    assert "Manage Server" in ask("clear leaderboard")
    assert "Player" in ask("show leaderboard")
    assert 'Cleared the "main"' in ask("clear leaderboard", admin=True)
    assert "empty" in ask("show leaderboard")
    assert "Player" in ask("show leaderboard", guild=4)
    assert "Player" in ask("show week-2 leaderboard")
    assert 'Cleared the "week-2"' in ask("clear week-2", admin=True)
    assert "empty" in ask("show week-2 leaderboard")


@pytest.mark.parametrize("command", ["save this", "leaderboard", "undo", "clear leaderboard"])
def test_dm_refusal(model, command):
    assert "only work in a server" in ask(command, guild=None, admin=True)


def test_missing_image_and_unusable_model_output(model):
    assert "Attach a screenshot" in ask("save results")
    model.outputs = iter(["bad JSON", results(("Player", "?"))])
    reply = ask("save results", images=(IMAGE, SECOND))
    assert "No valid results" in reply
    assert "Skipped rows: 1" in reply
    assert "Unreadable model responses: 1" in reply
    assert "empty" in ask("leaderboard")


def test_default_and_maximum_display_limit(model):
    model.outputs = iter([results(*[(f"Player {index}", str(index)) for index in range(30)])])
    ask("save this", images=(IMAGE,))
    assert len(ask("leaderboard").splitlines()) == 11
    assert len(ask("leaderboard top 999").splitlines()) == 26


def test_echo_model_image_reply(monkeypatch):
    monkeypatch.setattr(features, "_model", EchoModel)
    assert "echo model cannot read images" in ask("save this", images=(IMAGE,))
    assert "echo model cannot read images" in ask("analyze this", images=(IMAGE,))
