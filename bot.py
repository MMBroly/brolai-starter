import logging
import re

import discord

from config import Config, get_config
from features import Context, dispatch


logger = logging.getLogger(__name__)


def strip_mention(text: str, bot_id: int) -> str:
    return re.sub(rf"<@!?{bot_id}>", "", text).strip()


class StarterClient(discord.Client):
    def __init__(self, config: Config) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.messages = True
        intents.message_content = True
        super().__init__(intents=intents)
        self.config = config

    async def on_message(self, message: discord.Message) -> None:
        if self.user is None or message.author.bot:
            return

        guild_id = message.guild.id if message.guild else None
        if guild_id is None:
            if not self.config.dms_enabled:
                return
        elif self.config.allowed_guild_ids and guild_id not in self.config.allowed_guild_ids:
            return

        bot_id = self.user.id
        if not any(user.id == bot_id for user in message.mentions):
            return

        text = strip_mention(message.content, bot_id)
        if not text or text == message.content.strip():
            return

        ctx = Context(
            user_id=message.author.id,
            channel_id=message.channel.id,
            guild_id=guild_id,
            text=text[:self.config.max_input_chars],
        )
        try:
            reply = await dispatch(ctx)
        except Exception:
            logger.exception("Could not generate a reply")
            reply = "Something went wrong."

        if reply:
            await message.reply(reply[:2000], allowed_mentions=discord.AllowedMentions.none())


def main() -> None:
    config = get_config()
    if not config.discord_token or config.discord_token == "YOUR_TOKEN":
        raise SystemExit("Set DISCORD_TOKEN in .env before running the bot.")
    StarterClient(config).run(config.discord_token)


if __name__ == "__main__":
    main()
