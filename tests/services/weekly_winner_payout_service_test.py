import unittest
from unittest.mock import AsyncMock, Mock, patch

from ironforgedcore.services.ingot_service import IngotServiceResponse

from ironforgedbot.services.weekly_winner_payout_service import (
    WeeklyCompetitionWinner,
    WeeklyWinnerPayoutService,
)


class TestWeeklyWinnerPayoutService(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Mock()

    @patch("ironforgedbot.services.weekly_winner_payout_service.create_ingot_service")
    async def test_pay_weekly_winners_applies_place_awards_and_reason(
        self, mock_create_ingot_service
    ):
        ingot_service = AsyncMock()
        ingot_service.try_add_ingots.side_effect = [
            IngotServiceResponse(True, "Ingots added", 100_100),
            IngotServiceResponse(True, "Ingots added", 50_200),
        ]
        mock_create_ingot_service.return_value = ingot_service
        service = WeeklyWinnerPayoutService(self.session)
        winners = [
            WeeklyCompetitionWinner(1, "First", 101),
            WeeklyCompetitionWinner(2, "Second", 102),
        ]

        results = await service.pay_weekly_winners(
            competition_id=987,
            competition_name="Weekly spin",
            winners=winners,
            admin_discord_id=500,
        )

        mock_create_ingot_service.assert_called_once_with(self.session)
        self.assertEqual([result.amount for result in results], [100_000, 50_000])
        self.assertEqual(
            ingot_service.try_add_ingots.await_args_list[0].args,
            (101, 100_000, 500, "Weekly spin: rank 1"),
        )
        self.assertEqual(
            ingot_service.try_add_ingots.await_args_list[1].args,
            (102, 50_000, 500, "Weekly spin: rank 2"),
        )

    @patch("ironforgedbot.services.weekly_winner_payout_service.CONFIG")
    @patch("ironforgedbot.services.weekly_winner_payout_service.create_ingot_service")
    async def test_pay_weekly_winners_uses_configured_awards(
        self, mock_create_ingot_service, mock_config
    ):
        ingot_service = AsyncMock()
        ingot_service.try_add_ingots.side_effect = [
            IngotServiceResponse(True, "Ingots added", 7_600),
            IngotServiceResponse(True, "Ingots added", 3_200),
        ]
        mock_create_ingot_service.return_value = ingot_service
        mock_config.WEEKLY_WINNER_PAYOUTS = (7_500, 3_000)
        service = WeeklyWinnerPayoutService(self.session)

        results = await service.pay_weekly_winners(
            competition_id=987,
            competition_name="Weekly spin",
            winners=[
                WeeklyCompetitionWinner(1, "First", 101),
                WeeklyCompetitionWinner(2, "Second", 102),
            ],
            admin_discord_id=500,
        )

        self.assertEqual([result.amount for result in results], [7_500, 3_000])
        self.assertEqual(
            [call.args[1] for call in ingot_service.try_add_ingots.await_args_list],
            [7_500, 3_000],
        )

    @patch("ironforgedbot.services.weekly_winner_payout_service.create_ingot_service")
    async def test_pay_weekly_winners_continues_after_individual_failure(
        self, mock_create_ingot_service
    ):
        ingot_service = AsyncMock()
        ingot_service.try_add_ingots.side_effect = [
            RuntimeError("Temporary database error"),
            IngotServiceResponse(True, "Ingots added", 50_200),
        ]
        mock_create_ingot_service.return_value = ingot_service
        service = WeeklyWinnerPayoutService(self.session)
        winners = [
            WeeklyCompetitionWinner(1, "First", 101),
            WeeklyCompetitionWinner(2, "Second", 102),
        ]

        with patch("ironforgedbot.services.weekly_winner_payout_service.logger"):
            results = await service.pay_weekly_winners(
                competition_id=987,
                competition_name="Weekly spin",
                winners=winners,
                admin_discord_id=500,
            )

        self.assertFalse(results[0].result.status)
        self.assertTrue(results[1].result.status)
        self.assertEqual(ingot_service.try_add_ingots.await_count, 2)

    @patch("ironforgedbot.services.weekly_winner_payout_service.create_ingot_service")
    async def test_pay_weekly_winners_skips_unresolved_winner_without_shifting_places(
        self, mock_create_ingot_service
    ):
        ingot_service = AsyncMock()
        ingot_service.try_add_ingots.return_value = IngotServiceResponse(
            True, "Ingots added", 25_200
        )
        mock_create_ingot_service.return_value = ingot_service
        service = WeeklyWinnerPayoutService(self.session)
        winners = [
            WeeklyCompetitionWinner(1, "First", 101),
            WeeklyCompetitionWinner(
                2,
                "Missing",
                None,
                "Missing is not a server member",
            ),
            WeeklyCompetitionWinner(3, "Third", 103),
        ]

        results = await service.pay_weekly_winners(
            competition_id=987,
            competition_name="Weekly spin",
            winners=winners,
            admin_discord_id=500,
        )

        self.assertEqual([result.place for result in results], [1, 2, 3])
        self.assertEqual(
            [result.amount for result in results], [100_000, 50_000, 25_000]
        )
        self.assertEqual(results[1].result.message, "Missing is not a server member")
        self.assertFalse(results[1].result.status)
        self.assertEqual(
            [call.args[1] for call in ingot_service.try_add_ingots.await_args_list],
            [100_000, 25_000],
        )
