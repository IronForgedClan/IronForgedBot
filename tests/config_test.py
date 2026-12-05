import copy
import unittest
from unittest.mock import patch

from ironforgedbot.config import Config
from ironforgedcore.config import ENVIRONMENT
from tests.helpers import VALID_CONFIG


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.valid_config = VALID_CONFIG.copy()
        self.invalid_str_config = copy.copy(VALID_CONFIG)
        self.invalid_str_config["SHEET_ID"] = ""
        self.invalid_int_config = copy.copy(VALID_CONFIG)
        self.invalid_int_config["GUILD_ID"] = ""

    @patch.dict("os.environ", VALID_CONFIG)
    @patch("ironforgedcore.config.load_dotenv")
    def test_creates_config_with_valid_environment(self, mock_dotenv):
        result = Config()

        self.assertIsNotNone(result)
        self.assertEqual(result.TEMP_DIR, VALID_CONFIG["TEMP_DIR"])
        self.assertEqual(result.SHEET_ID, VALID_CONFIG["SHEET_ID"])
        self.assertEqual(result.GUILD_ID, int(VALID_CONFIG["GUILD_ID"]))
        self.assertEqual(result.BOT_TOKEN, VALID_CONFIG["BOT_TOKEN"])
        self.assertEqual(result.WOM_GROUP_ID, int(VALID_CONFIG["WOM_GROUP_ID"]))
        self.assertEqual(result.WOM_API_KEY, VALID_CONFIG["WOM_API_KEY"])
        self.assertEqual(
            result.AUTOMATION_CHANNEL_ID, int(VALID_CONFIG["AUTOMATION_CHANNEL_ID"])
        )
        mock_dotenv.assert_called_once()

    @patch.dict("os.environ", VALID_CONFIG, clear=True)
    @patch("ironforgedcore.config.load_dotenv")
    def test_uses_default_weekly_spin_settings(self, mock_dotenv):
        result = Config()

        self.assertEqual(
            result.WEEKLY_WINNER_PAYOUTS,
            (
                100_000,
                50_000,
                25_000,
                22_000,
                17_000,
                15_000,
                13_000,
                12_000,
                11_000,
                10_000,
            ),
        )
        self.assertEqual(result.WEEKLY_SPIN_REROLL_COST, 2500)
        self.assertEqual(result.WEEKLY_SPIN_REROLL_WINDOW_SECONDS, 900)
        self.assertEqual(result.WEEKLY_SPIN_VIEW_TIMEOUT_SECONDS, 64800)
        self.assertEqual(result.WEEKLY_SPIN_REROLL_PAYMENT_TIMEOUT_SECONDS, 30)
        self.assertEqual(result.WEEKLY_SPIN_REVEAL_DELAY_SECONDS, 10.5)
        self.assertEqual(result.WEEKLY_SPIN_LOCK_COST, 10000)
        self.assertEqual(result.WEEKLY_SPIN_LOCK_WINDOW_SECONDS, 60)

    @patch.dict(
        "os.environ",
        {
            **VALID_CONFIG,
            "WEEKLY_SPIN_REROLL_COST": "3000",
            "WEEKLY_SPIN_REROLL_WINDOW_SECONDS": "1800",
            "WEEKLY_SPIN_VIEW_TIMEOUT_SECONDS": "3600",
            "WEEKLY_SPIN_REROLL_PAYMENT_TIMEOUT_SECONDS": "45",
            "WEEKLY_SPIN_REVEAL_DELAY_SECONDS": "5.25",
            "WEEKLY_SPIN_LOCK_COST": "12000",
            "WEEKLY_SPIN_LOCK_WINDOW_SECONDS": "90",
        },
        clear=True,
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_loads_weekly_spin_settings_from_environment(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.WEEKLY_SPIN_REROLL_COST, 3000)
        self.assertEqual(result.WEEKLY_SPIN_REROLL_WINDOW_SECONDS, 1800)
        self.assertEqual(result.WEEKLY_SPIN_VIEW_TIMEOUT_SECONDS, 3600)
        self.assertEqual(result.WEEKLY_SPIN_REROLL_PAYMENT_TIMEOUT_SECONDS, 45)
        self.assertEqual(result.WEEKLY_SPIN_REVEAL_DELAY_SECONDS, 5.25)
        self.assertEqual(result.WEEKLY_SPIN_LOCK_COST, 12000)
        self.assertEqual(result.WEEKLY_SPIN_LOCK_WINDOW_SECONDS, 90)

    @patch.dict(
        "os.environ",
        {**VALID_CONFIG, "WEEKLY_WINNER_PAYOUTS": "7500, 3000, 1000"},
        clear=True,
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_loads_weekly_winner_payouts_from_environment(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.WEEKLY_WINNER_PAYOUTS, (7500, 3000, 1000))

    @patch.dict(
        "os.environ",
        {**VALID_CONFIG, "WEEKLY_WINNER_PAYOUTS": "7500,0"},
        clear=True,
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_rejects_nonpositive_weekly_winner_payouts(self, mock_dotenv):
        with self.assertRaisesRegex(ValueError, "WEEKLY_WINNER_PAYOUTS"):
            Config()

    @patch.dict(
        "os.environ",
        {**VALID_CONFIG, "WEEKLY_SPIN_REVEAL_DELAY_SECONDS": "-1"},
        clear=True,
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_rejects_nonpositive_weekly_spin_reveal_delay(self, mock_dotenv):
        with self.assertRaisesRegex(ValueError, "WEEKLY_SPIN_REVEAL_DELAY_SECONDS"):
            Config()

    def test_raises_value_error_for_empty_string_field(self):
        with patch.dict("os.environ", self.invalid_str_config):
            with self.assertRaises(ValueError) as context:
                Config()

            self.assertEqual(
                str(context.exception),
                "Configuration key 'SHEET_ID' (str) is missing or empty",
            )

    def test_raises_value_error_for_empty_int_field(self):
        with patch.dict("os.environ", self.invalid_int_config):
            with self.assertRaises(ValueError) as context:
                Config()

            self.assertEqual(
                str(context.exception),
                "Configuration key 'GUILD_ID' (int) is missing or empty",
            )

    @patch.dict("os.environ", {**VALID_CONFIG, "ENVIRONMENT": "dev"})
    @patch("ironforgedcore.config.load_dotenv")
    def test_sets_development_environment(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.ENVIRONMENT, ENVIRONMENT.DEVELOPMENT)

    @patch.dict("os.environ", {**VALID_CONFIG, "ENVIRONMENT": "staging"})
    @patch("ironforgedcore.config.load_dotenv")
    def test_sets_staging_environment(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.ENVIRONMENT, ENVIRONMENT.STAGING)

    @patch.dict(
        "os.environ",
        {
            **VALID_CONFIG,
            "TRICK_OR_TREAT_ENABLED": "True",
            "TRICK_OR_TREAT_CHANNEL_ID": "999",
        },
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_enables_trick_or_treat_feature(self, mock_dotenv):
        result = Config()

        self.assertTrue(result.TRICK_OR_TREAT_ENABLED)
        self.assertEqual(result.TRICK_OR_TREAT_CHANNEL_ID, 999)

    @patch.dict("os.environ", {**VALID_CONFIG, "TRICK_OR_TREAT_ENABLED": "False"})
    @patch("ironforgedcore.config.load_dotenv")
    def test_disables_trick_or_treat_feature(self, mock_dotenv):
        result = Config()

        self.assertFalse(result.TRICK_OR_TREAT_ENABLED)
        self.assertEqual(result.TRICK_OR_TREAT_CHANNEL_ID, 0)

    @patch.dict("os.environ", {**VALID_CONFIG, "BOTW_SOTW_CHANNEL_ID": "999"})
    @patch("ironforgedcore.config.load_dotenv")
    def test_loads_botw_sotw_channel_id(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.BOTW_SOTW_CHANNEL_ID, 999)

    def test_validates_botw_sotw_channel_id_required(self):
        invalid_config = self.valid_config.copy()
        invalid_config["BOTW_SOTW_CHANNEL_ID"] = "0"

        with patch.dict("os.environ", invalid_config):
            with self.assertRaises(ValueError) as context:
                Config()

            self.assertIn("BOTW_SOTW_CHANNEL_ID", str(context.exception))

    @patch.dict(
        "os.environ", {**VALID_CONFIG, "TRICK_OR_TREAT_COOLDOWN_SECONDS": "7200"}
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_sets_trick_or_treat_cooldown(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.TRICK_OR_TREAT_COOLDOWN_SECONDS, 7200)

    def test_validates_all_required_fields(self):
        missing_token_config = self.valid_config.copy()
        missing_token_config["BOT_TOKEN"] = ""

        with patch.dict("os.environ", missing_token_config):
            with self.assertRaises(ValueError) as context:
                Config()

            self.assertIn("BOT_TOKEN", str(context.exception))

    @patch.dict(
        "os.environ",
        {
            **VALID_CONFIG,
            "CRON_SYNC_MEMBERS": "30 5,17 * * *",
        },
    )
    @patch("ironforgedcore.config.load_dotenv")
    def test_loads_custom_cron_schedule(self, mock_dotenv):
        result = Config()
        self.assertEqual(result.CRON_SYNC_MEMBERS, "30 5,17 * * *")

    @patch.dict("os.environ", VALID_CONFIG)
    @patch("ironforgedcore.config.load_dotenv")
    def test_uses_default_cron_schedule_when_not_specified(self, mock_dotenv):
        result = Config()

        self.assertEqual(result.CRON_SYNC_MEMBERS, "50 3,15 * * *")
        self.assertEqual(result.CRON_REFRESH_RANKS, "10 4,16 * * *")
        self.assertEqual(result.CRON_CHECK_ACTIVITY, "0 1 * * 1")
        self.assertEqual(result.CRON_PAYROLL, "0 6 1 * *")
