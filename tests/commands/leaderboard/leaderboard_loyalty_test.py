import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from tests.helpers import VALID_CONFIG

from ironforgedbot.commands.leaderboard.leaderboard_embeds import (
    build_leaderboard_embeds,
)
from ironforgedbot.commands.leaderboard.leaderboard_loyalty import (
    LOYALTY_LEADERBOARD,
    fetch_loyalty,
    format_tenure,
)
from ironforgedbot.commands.leaderboard.leaderboard_registry import LEADERBOARD_TYPES
from ironforgedbot.commands.leaderboard.leaderboard_types import (
    LeaderboardConfig,
    LeaderboardEntry,
)
from ironforgedbot.config import CONFIG


@patch.dict("os.environ", VALID_CONFIG)
class TestFetchLoyalty(unittest.IsolatedAsyncioTestCase):
    async def test_returns_tenure_days_for_active_non_prospects(self):
        mock_session = AsyncMock()
        mock_member_service = AsyncMock()
        today = datetime.now(tz=timezone.utc).date()
        member = AsyncMock()
        member.discord_id = 123
        member.nickname = "Alice"
        member.joined_date = datetime.combine(
            today - timedelta(days=800), datetime.min.time(), tzinfo=timezone.utc
        )
        mock_member_service.get_all_active_members.return_value = [member]

        with patch(
            "ironforgedbot.commands.leaderboard.leaderboard_loyalty.create_member_service",
            return_value=mock_member_service,
        ):
            results = await fetch_loyalty(mock_session)

        self.assertEqual(
            results,
            [
                LeaderboardEntry(
                    123,
                    "Alice",
                    800,
                    (today - timedelta(days=800)).strftime("%Y-%m-%d"),
                )
            ],
        )
        mock_member_service.get_all_active_members.assert_called_once_with(
            include_prospects=False
        )

    async def test_keeps_members_with_missing_join_dates_at_unknown_value(self):
        mock_session = AsyncMock()
        mock_member_service = AsyncMock()
        member = AsyncMock()
        member.discord_id = 456
        member.nickname = "Bob"
        member.joined_date = None
        mock_member_service.get_all_active_members.return_value = [member]

        with patch(
            "ironforgedbot.commands.leaderboard.leaderboard_loyalty.create_member_service",
            return_value=mock_member_service,
        ):
            results = await fetch_loyalty(mock_session)

        self.assertEqual(results, [LeaderboardEntry(456, "Bob", -1)])


@patch.dict("os.environ", VALID_CONFIG)
class TestLoyaltyLeaderboard(unittest.TestCase):
    def test_is_leaderboard_config(self):
        self.assertIsInstance(LOYALTY_LEADERBOARD, LeaderboardConfig)

    def test_description_links_create_ticket_channel(self):
        channel_id = CONFIG.CREATE_TICKET_CHANNEL_ID
        self.assertIn(f"<#{channel_id}>", LOYALTY_LEADERBOARD.description)

    def test_is_registered(self):
        self.assertIs(LEADERBOARD_TYPES["loyalty"], LOYALTY_LEADERBOARD)

    def test_sorts_by_tenure_and_formats_unknown_last(self):
        entries = [
            LeaderboardEntry(1, "Unknown", -1),
            LeaderboardEntry(2, "New", 30),
            LeaderboardEntry(3, "Veteran", 800, "2023-01-01"),
        ]

        entries.sort(key=LOYALTY_LEADERBOARD.sort_key, reverse=True)

        self.assertEqual(
            [entry.nickname for entry in entries], ["Veteran", "New", "Unknown"]
        )
        self.assertEqual(
            LOYALTY_LEADERBOARD.value_formatter(entries[0]),
            format_tenure(
                date.fromisoformat(entries[0].detail),
                datetime.now(tz=timezone.utc).date(),
            ),
        )
        self.assertEqual(LOYALTY_LEADERBOARD.value_formatter(entries[-1]), "Unknown")

    def test_renders_joined_date_before_tenure_column(self):
        entry = LeaderboardEntry(3, "Veteran", 800, "2023-01-01")

        embed = build_leaderboard_embeds([entry], LOYALTY_LEADERBOARD)[0]
        description = embed.description
        expected_tenure = format_tenure(
            date.fromisoformat(entry.detail),
            datetime.now(tz=timezone.utc).date(),
        )

        self.assertLess(description.index("Joined"), description.index("Tenure"))
        self.assertLess(
            description.index("2023-01-01"), description.index(expected_tenure)
        )

    def test_formats_tenure_with_calendar_units(self):
        self.assertEqual(
            format_tenure(date(2024, 1, 1), date(2024, 12, 30)), "11mo 29d"
        )
        self.assertEqual(format_tenure(date(2023, 1, 31), date(2023, 2, 28)), "1mo")
        self.assertEqual(format_tenure(date(2024, 2, 29), date(2025, 2, 28)), "1y")
        self.assertEqual(format_tenure(date(2025, 5, 1), date(2025, 5, 1)), "0d")

    def test_formats_missing_or_future_join_date_as_zero_or_unknown(self):
        self.assertEqual(format_tenure(None, date(2025, 5, 1)), "Unknown")
        self.assertEqual(format_tenure(date(2025, 5, 2), date(2025, 5, 1)), "0d")


if __name__ == "__main__":
    unittest.main()
