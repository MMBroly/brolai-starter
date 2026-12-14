import asyncio
from decimal import Decimal
import re

from config import get_config
import features
from features import Context, feature
from model import ECHO_IMAGE_REPLY
from result_parser import EXTRACTION_PROMPT, Result, parse_results
from storage import Storage


_BOARD = r"(?a:[a-z0-9 -]{1,30})"
_SAVE = rf"^(?:save this|add results|save results)(?: (?:to|for) (?P<board>{_BOARD}))?\Z"
_SHOW = rf"^(?:leaderboard|show(?: (?P<board>{_BOARD}))? leaderboard)(?: top (?P<limit>[0-9]+))?\Z"
_CLEAR = rf"^clear (?P<board>{_BOARD})\Z"
_SERVER_ONLY = "Screenshot leaderboards only work in a server."


def _board_name(name: str | None) -> str:
    return " ".join((name or "main").lower().split()) or "main"


def _match(pattern: str, text: str) -> re.Match[str]:
    match = re.fullmatch(pattern, text, re.IGNORECASE)
    assert match is not None
    return match


def _storage() -> Storage:
    return Storage(get_config().db_path)


@feature(_SAVE)
async def save(ctx: Context) -> str:
    if ctx.guild_id is None:
        return _SERVER_ONLY
    if not ctx.images:
        return "Attach a screenshot to save results."

    rows: dict[str, Result] = {}
    skipped = unreadable = 0
    model = features._model()
    for image in ctx.images:
        try:
            output = await model.reply(EXTRACTION_PROMPT, "Read the visible results.", images=(image,))
        except Exception:
            return "Could not read the screenshots. Check that the configured model supports images."
        if output == ECHO_IMAGE_REPLY:
            return ECHO_IMAGE_REPLY
        try:
            results, invalid = parse_results(output)
        except ValueError:
            unreadable += 1
            continue

        skipped += invalid
        for result in results:
            previous = rows.get(result.key)
            if previous is None or result.score > previous.score:
                rows[result.key] = result

    details = f" Skipped rows: {skipped}." if skipped else ""
    if unreadable:
        details += f" Unreadable model responses: {unreadable}."
    if not rows:
        return "No valid results were found. Nothing was saved." + details

    board = _board_name(_match(_SAVE, ctx.text)["board"])
    await asyncio.to_thread(_storage().save, ctx.guild_id, ctx.user_id, board, list(rows.values()))
    return f'Saved results to "{board}" ({len(rows)} names).' + details


def _format_score(value: str) -> str:
    number = format(Decimal(value), ",f")
    return number.rstrip("0").rstrip(".") if "." in number else number


@feature(_SHOW)
async def show(ctx: Context) -> str:
    if ctx.guild_id is None:
        return _SERVER_ONLY
    match = _match(_SHOW, ctx.text)
    board = _board_name(match["board"])
    digits = (match["limit"] or "10").lstrip("0")[:3]
    limit = min(25, max(1, int(digits or "0")))
    rows = await asyncio.to_thread(_storage().show, ctx.guild_id, board, limit)
    if not rows:
        return f'The "{board}" leaderboard is empty.'
    updated = rows[0][3].split(".")[0]
    entries = [f"{rank}. {name}, {_format_score(score)}" for rank, name, score, _ in rows]
    return "\n".join([f'Leaderboard "{board}" (last updated {updated} UTC)', *entries])


@feature(r"^undo(?: my last upload)?\Z")
async def undo(ctx: Context) -> str:
    if ctx.guild_id is None:
        return _SERVER_ONLY
    board = await asyncio.to_thread(_storage().undo, ctx.guild_id, ctx.user_id)
    if board is None:
        return "You have no uploads to undo on this server."
    return f'Undid your last upload to "{board}".'


@feature(_CLEAR)
async def clear(ctx: Context) -> str:
    if ctx.guild_id is None:
        return _SERVER_ONLY
    if not ctx.is_admin:
        return "You need the Manage Server permission to clear a leaderboard."
    board = _board_name(_match(_CLEAR, ctx.text)["board"])
    if board == "leaderboard":
        board = "main"
    deleted = await asyncio.to_thread(_storage().clear, ctx.guild_id, board)
    if not deleted:
        return f'The "{board}" leaderboard is already empty.'
    return f'Cleared the "{board}" leaderboard.'
