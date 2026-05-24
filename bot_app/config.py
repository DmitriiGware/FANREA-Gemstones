from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path = BASE_DIR / ".env") -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def _parse_admin_ids(value: str) -> list[int]:
    ids: list[int] = []
    for item in value.replace(";", ",").split(","):
        item = item.strip()
        if item:
            ids.append(int(item))
    return ids


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: list[int]
    db_path: Path
    default_usd_rub_rate: float
    sber_rate_url: str | None
    sber_usd_rub_rate: float | None


def get_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Заполните BOT_TOKEN в .env")

    return Config(
        bot_token=token,
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
        db_path=BASE_DIR / os.getenv("DB_PATH", "fanrea_bot.sqlite3"),
        default_usd_rub_rate=float(os.getenv("DEFAULT_USD_RUB_RATE", "90")),
        sber_rate_url=os.getenv("SBER_RATE_URL") or None,
        sber_usd_rub_rate=(
            float(os.environ["SBER_USD_RUB_RATE"])
            if os.getenv("SBER_USD_RUB_RATE")
            else None
        ),
    )
