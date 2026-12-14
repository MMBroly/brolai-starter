# Discord bot starter

A minimal Discord bot that replies when you mention it.
It comes with a ping feature and an echo model.
Add your own features and plug in any model adapter.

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

5. Set `DISCORD_TOKEN` in `.env`, then run `python bot.py`. Mention the bot followed by `ping` to get `pong`. Any other nonempty message with a bot mention falls back to the echo model, which needs no model API key.

Environment variables override values in `.env`. Set `BOT_NAME` to change the name used in the system prompt, `DMS_ENABLED=true` to accept mentions in direct messages, and `MAX_INPUT_CHARS` to change the default 2,000-character input cap.

## Add a feature

Add an async handler in `features.py`. The regex searches the mention-stripped text case-insensitively. Matching handlers run in registration order. Returning `None` lets dispatch continue, and the first string wins. If no handler returns a string, the model gets the text and `system_prompt.txt`.

```python
@feature(r"^hello$")
async def hello(ctx: Context) -> str:
    return "Hello!"
```

`Context` supplies `user_id`, `channel_id`, `guild_id` (which is `None` in DMs), and `text`.

## Add a model

Save your adapter in `mymodel.py` and set `MODEL=mymodel:MyModel` in `.env`. The bot instantiates your `Model` subclass without constructor arguments. Edit `system_prompt.txt` to change the prompt. The bot replaces `{bot_name}` with the configured name.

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
- User text goes to whatever model you wire in. Review where that adapter sends it and how the service handles it.

## Tests

In your virtual environment, install pytest with `python -m pip install pytest` and run `python -m pytest -q`. The tests run locally without Discord or a model service.
