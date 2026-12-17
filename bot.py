"""Entry point: python bot.py"""

import logging
import os

from dotenv import load_dotenv

from cdr_bot.config import load_settings
from cdr_bot.service import CdrService
from cdr_bot.telegram_bot import build_bot
from cdr_bot.whitelist import Whitelist


def main() -> None:
    load_dotenv()
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    )
    log = logging.getLogger("cdr_bot")

    settings = load_settings()
    if not settings.admin_ids:
        log.warning("ADMIN_IDS is empty: nobody will be able to use the bot or manage access.")

    service = CdrService(settings)
    try:
        mapping = service.reload_mapping()
        log.info("Mapping loaded: %d agents", len(mapping.agents))
    except Exception:
        log.exception("Could not load the mapping; fix it and use /reload")

    bot = build_bot(settings, service, Whitelist(settings.whitelist_file, settings.admin_ids))
    log.info("Bot started")
    bot.infinity_polling()


if __name__ == "__main__":
    main()
