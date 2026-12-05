import logging
import os
import sys

from ironforgedbot import __version__
from ironforgedcore.config import BaseConfig

logger = logging.getLogger(__name__)


class Config(BaseConfig):
    def __init__(self) -> None:
        super().__init__()

        self.BOT_VERSION: str = __version__
        self.TEMP_DIR: str = os.getenv("TEMP_DIR", "./temp")
        self.SHEET_ID: str = os.getenv("SHEET_ID", "")
        self.GUILD_ID: int = int(os.getenv("GUILD_ID") or 0)
        self.BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
        self.WOM_GROUP_ID: int = int(os.getenv("WOM_GROUP_ID") or 0)
        self.WOM_API_KEY: str = os.getenv("WOM_API_KEY", "")
        self.AUTOMATION_CHANNEL_ID: int = int(os.getenv("AUTOMATION_CHANNEL_ID") or 0)
        self.RAFFLE_CHANNEL_ID: int = int(os.getenv("RAFFLE_CHANNEL_ID") or 0)
        self.INGOT_SHOP_CHANNEL_ID: int = int(os.getenv("INGOT_SHOP_CHANNEL_ID") or 0)
        self.RULES_CHANNEL_ID: int = int(os.getenv("RULES_CHANNEL_ID") or 0)
        self.RANKINGS_CHANNEL_ID: int = int(os.getenv("RANKINGS_CHANNEL_ID") or 0)
        self.BOT_COMMANDS_CHANNEL_ID: int = int(
            os.getenv("BOT_COMMANDS_CHANNEL_ID") or 0
        )
        self.BOT_CHANGELOG_CHANNEL_ID: int = int(
            os.getenv("BOT_CHANGELOG_CHANNEL_ID") or 0
        )
        self.CREATE_TICKET_CHANNEL_ID: int = int(
            os.getenv("CREATE_TICKET_CHANNEL_ID") or 0
        )
        self.BOTW_SOTW_CHANNEL_ID: int = int(os.getenv("BOTW_SOTW_CHANNEL_ID") or 0)
        self.TRICK_OR_TREAT_ENABLED: bool = (
            os.getenv("TRICK_OR_TREAT_ENABLED", "False") == "True"
        )
        self.TRICK_OR_TREAT_CHANNEL_ID: int = (
            int(os.getenv("TRICK_OR_TREAT_CHANNEL_ID") or 0)
            if self.TRICK_OR_TREAT_ENABLED
            else 0
        )
        self.TRICK_OR_TREAT_COOLDOWN_SECONDS: int = int(
            os.getenv("TRICK_OR_TREAT_COOLDOWN_SECONDS") or 3600
        )

        self.WEEKLY_SPIN_REROLL_COST: int = int(
            os.getenv("WEEKLY_SPIN_REROLL_COST") or 2500
        )
        self.WEEKLY_SPIN_REROLL_WINDOW_SECONDS: int = int(
            os.getenv("WEEKLY_SPIN_REROLL_WINDOW_SECONDS") or 900
        )
        self.WEEKLY_SPIN_VIEW_TIMEOUT_SECONDS: int = int(
            os.getenv("WEEKLY_SPIN_VIEW_TIMEOUT_SECONDS") or 64800
        )
        self.WEEKLY_SPIN_REROLL_PAYMENT_TIMEOUT_SECONDS: int = int(
            os.getenv("WEEKLY_SPIN_REROLL_PAYMENT_TIMEOUT_SECONDS") or 30
        )
        self.WEEKLY_SPIN_REVEAL_DELAY_SECONDS: float = float(
            os.getenv("WEEKLY_SPIN_REVEAL_DELAY_SECONDS") or 10.5
        )
        self.WEEKLY_SPIN_LOCK_COST: int = int(
            os.getenv("WEEKLY_SPIN_LOCK_COST") or 10000
        )
        self.WEEKLY_SPIN_LOCK_WINDOW_SECONDS: int = int(
            os.getenv("WEEKLY_SPIN_LOCK_WINDOW_SECONDS") or 60
        )
        weekly_winner_payouts = os.getenv(
            "WEEKLY_WINNER_PAYOUTS",
            "100000,50000,25000,22000,17000,15000,13000,12000,11000,10000",
        )
        try:
            self.WEEKLY_WINNER_PAYOUTS: tuple[int, ...] = tuple(
                int(payout.strip()) for payout in weekly_winner_payouts.split(",")
            )
        except ValueError as e:
            raise ValueError(
                "Configuration key 'WEEKLY_WINNER_PAYOUTS' must be a comma-separated "
                "list of positive integers"
            ) from e
        if not self.WEEKLY_WINNER_PAYOUTS or any(
            payout <= 0 for payout in self.WEEKLY_WINNER_PAYOUTS
        ):
            raise ValueError(
                "Configuration key 'WEEKLY_WINNER_PAYOUTS' must be a comma-separated "
                "list of positive integers"
            )

        # Limited Time Mode (LTM) tracker (optional)
        # Both must be set for LTM tracking to be enabled.
        self.WOM_LTM_BASE_URL: str = os.getenv("WOM_LTM_BASE_URL", "")
        self.WOM_LTM_GROUP_ID: int = int(os.getenv("WOM_LTM_GROUP_ID") or 0)

        # Standard cron format: "minute hour day month day_of_week"
        # All times are in UTC
        self.CRON_SYNC_MEMBERS: str = os.getenv("CRON_SYNC_MEMBERS", "50 3,15 * * *")
        self.CRON_REFRESH_RANKS: str = os.getenv("CRON_REFRESH_RANKS", "10 4,16 * * *")
        self.CRON_CHECK_ACTIVITY: str = os.getenv("CRON_CHECK_ACTIVITY", "0 1 * * 1")
        self.CRON_CHECK_DISCREPANCIES: str = os.getenv(
            "CRON_CHECK_DISCREPANCIES", "0 0 * * 0"
        )
        self.CRON_CLEAR_CACHES: str = os.getenv("CRON_CLEAR_CACHES", "*/10 * * * *")
        self.CRON_PAYROLL: str = os.getenv("CRON_PAYROLL", "0 6 1 * *")

        self.validate_config()

    @property
    def ltm_enabled(self) -> bool:
        return bool(self.WOM_LTM_BASE_URL and self.WOM_LTM_GROUP_ID > 0)

    def validate_config(self) -> None:
        optional_keys = {
            "WOM_LTM_BASE_URL",
            "WOM_LTM_GROUP_ID",
            "TRICK_OR_TREAT_CHANNEL_ID",
            "TRICK_OR_TREAT_COOLDOWN_SECONDS",
        }

        for key, value in vars(self).items():
            if key.startswith("CRON_"):
                # Skip validation for CRON_ variables (APScheduler will validate)
                continue
            if key in optional_keys:
                continue
            if isinstance(value, bool):
                continue
            if isinstance(value, str) and not value:
                raise ValueError(f"Configuration key '{key}' (str) is missing or empty")
            if isinstance(value, int) and value <= 0:
                raise ValueError(f"Configuration key '{key}' (int) is missing or empty")
            if isinstance(value, float) and value <= 0:
                raise ValueError(
                    f"Configuration key '{key}' (float) is missing or empty"
                )


try:
    CONFIG = Config()
    logger.info("Loaded local configuration successfully")
except Exception as e:
    logger.critical(e)
    sys.exit(1)
