from dataclasses import dataclass
from functools import cache
import os
from pathlib import Path


@dataclass(frozen=True)
class Config:
    discord_token: str
    model: str
    bot_name: str
    allowed_guild_ids: frozenset[int]
    dms_enabled: bool
    max_input_chars: int
    db_path: str = "starter.db"
    max_images: int = 5
    max_image_bytes: int = 8 * 1024 * 1024


def _read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}

    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or not key.strip():
            raise ValueError("Expected KEY=VALUE in .env")
        value = value.strip()
        if len(value) >= 2 and value[0] in "'\"" and value[-1] == value[0]:
            value = value[1:-1]
        values[key.strip()] = value
    return values


@cache
def get_config() -> Config:
    values = _read_env(Path(__file__).with_name(".env"))
    values.update(os.environ)

    dms_enabled = values.get("DMS_ENABLED", "false").strip().lower()
    if dms_enabled not in {"true", "false"}:
        raise ValueError("DMS_ENABLED must be true or false")

    max_input_chars = int(values.get("MAX_INPUT_CHARS", "2000"))
    if max_input_chars < 1:
        raise ValueError("MAX_INPUT_CHARS must be positive")

    allowed_guild_ids = frozenset(
        int(item) for item in values.get("ALLOWED_GUILD_IDS", "").split(",")
        if item.strip()
    )
    if any(guild_id < 1 for guild_id in allowed_guild_ids):
        raise ValueError("ALLOWED_GUILD_IDS must contain positive integers")

    max_images = int(values.get("MAX_IMAGES", Config.max_images))
    max_image_bytes = int(values.get("MAX_IMAGE_BYTES", Config.max_image_bytes))
    if max_images < 1 or max_image_bytes < 1:
        raise ValueError("MAX_IMAGES and MAX_IMAGE_BYTES must be positive")

    return Config(
        discord_token=values.get("DISCORD_TOKEN", ""),
        model=values.get("MODEL", "model:EchoModel"),
        bot_name=values.get("BOT_NAME", "Bot"),
        allowed_guild_ids=allowed_guild_ids,
        dms_enabled=dms_enabled == "true",
        max_input_chars=max_input_chars,
        db_path=values.get("DB_PATH", Config.db_path),
        max_images=max_images,
        max_image_bytes=max_image_bytes,
    )
