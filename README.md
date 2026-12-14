# Discord bot starter

Turn ranking and results screenshots into server leaderboards. Mention the bot with a screenshot to save scores, or ask it to show a board. The starter also supports chat through the model adapter you configure and comes with a ping command and an echo model.

## Setup and run

1. Create an application in the Discord Developer Portal. On its **Bot** page, create or reset the bot token and copy it.
2. Enable **Message Content Intent** under **Privileged Gateway Intents** on the **Bot** page.
3. In the OAuth2 URL Generator, select the `bot` scope and grant **Send Messages**, **Read Message History**, and **View Channels**. Use the generated URL to invite the bot to your server.
4. From your clone, run these commands with Python 3.10 or later.

   ```sh
   python -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   cp .env.example .env
   ```

5. Set `DISCORD_TOKEN` in `.env`, then run `python bot.py`. Mention the bot followed by `ping` to get `pong`. Unmatched mentions fall back to the echo model, which needs no model API key.

Environment variables override values in `.env`. Set `BOT_NAME` to change the name used in the system prompt, `DMS_ENABLED=true` to accept mentions in direct messages, and `MAX_INPUT_CHARS` to change the default 2,000-character input cap.

## Screenshot leaderboards

Mention the bot in a server and use one of these phrases.

| Phrase | Action |
| --- | --- |
| `save this` | Save screenshots attached to the mention message to `main`. |
| `add results to Weekly-2` | Save to a named board. `save results for Weekly-2` also works. |
| `leaderboard` or `show leaderboard top 5` | Show the main board. |
| `show Weekly-2 leaderboard top 15` | Show a named board. |
| `undo` or `undo my last upload` | Remove your most recent upload on this server, across all boards. |
| `clear leaderboard` or `clear Weekly-2` | Clear the main or named board. Requires Manage Server. |

Commands are case-insensitive. Board names can use up to 30 letters, digits, spaces, and hyphens. Boards are stored per server in SQLite at `DB_PATH` (default `starter.db`). Each board shows the best score for each name, matching names case-insensitively and collapsing whitespace. Ties share a rank and appear in name order. The timestamp reflects the newest remaining upload. The default view shows 10 entries and accepts up to 25.

Attach PNG, JPEG, or WebP screenshots to the mention message. The defaults are 5 images per message (`MAX_IMAGES`) and 8 MiB per image (`MAX_IMAGE_BYTES`). The bot checks the first 100 rows per image and reports skipped rows. Scores can include comma grouping, decimals, and case-insensitive K, M, or B suffixes.

Saving results requires a model that supports image input. The bot sends each screenshot separately and asks for a JSON object with a `rows` array. Each row must have a visible name and score as strings. The prompt asks the model to skip unreadable values, ranks, and decorations.

```json
{"rows":[{"name":"Sample Player","score":"12,345"}]}
```

## Add a feature

Add an async handler in `features.py`. The regex searches the mention-stripped text case-insensitively. Matching handlers run in registration order. Returning `None` lets dispatch continue, and the first string wins. If no handler returns a string, the model gets the text and `system_prompt.txt`.

```python
@feature(r"^hello$")
async def hello(ctx: Context) -> str:
    return "Hello!"
```

`Context` supplies `user_id`, `channel_id`, `guild_id` (which is `None` in DMs), `text`, `images` (a tuple), and `is_admin` (whether the author has Manage Server).

## Add a model

Save your adapter in `mymodel.py` and set `MODEL=mymodel:MyModel` in `.env`. The bot instantiates your `Model` subclass without constructor arguments. Edit `system_prompt.txt` to change the prompt. The bot replaces `{bot_name}` with the configured name.

The image-capable adapter contract is `async def reply(self, system: str, text: str, images: Sequence[Image] = ()) -> str`. Import `Sequence` from `collections.abc` and `Image` from `model`. Each frozen `Image` provides `data: bytes` and `mime: str`. The bot supplies the `images` keyword only for requests with images. A two-argument adapter like the text-only example below still works for ordinary chat.

```python
import asyncio
import json
from urllib.request import Request, urlopen

from model import Model


class MyModel(Model):
    async def reply(self, system: str, text: str) -> str:
        # Example only. Replace the URL and request and response formats.
        def request_reply() -> str:
            body = json.dumps({"system": system, "text": text}).encode()
            request = Request("https://example.invalid/reply", body, {"Content-Type": "application/json"})
            with urlopen(request, timeout=10) as response:
                return json.load(response)["reply"]

        return await asyncio.to_thread(request_reply)
```

## Safety

- Never commit `.env` or share your Discord token. Reset the token if it is exposed.
- Set `ALLOWED_GUILD_IDS` to a comma-separated list of server IDs to restrict guild replies. An empty list allows every server where the bot is installed. DMs are off by default and controlled separately.
- User text and screenshots go to whatever model you wire in. Review where that adapter sends it and how the service handles it.

## Tests

In your virtual environment, install pytest with `python -m pip install pytest` and run `python -m pytest -q`. The tests run locally without Discord or a model service.
