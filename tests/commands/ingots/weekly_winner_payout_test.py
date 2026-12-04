import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord

from ironforgedcore.services.ingot_service import IngotServiceResponse
from tests.helpers import VALID_CONFIG


@patch.dict("os.environ", VALID_CONFIG)
class TestWeeklyWinnerPayout(unittest.IsolatedAsyncioTestCase):
    @patch.dict("os.environ", VALID_CONFIG)
    def setUp(self):
        from ironforgedbot.commands.ingots.weekly_winner_payout_view import (
            WEEKLY_WINNER_PAYOUTS,
            WeeklyCompetitionWinner,
            WeeklyWinnerEditModal,
            WeeklyWinnerReviewView,
            _pay_weekly_winners,
            _resolve_weekly_winners,
        )
        from ironforgedbot.commands.ingots.cmd_pay_weekly_winners import (
            ManualCompetitionIdModal,
            cmd_pay_weekly_winners,
        )

        self.payouts = WEEKLY_WINNER_PAYOUTS
        self.winner_class = WeeklyCompetitionWinner
        self.edit_modal_class = WeeklyWinnerEditModal
        self.review_view_class = WeeklyWinnerReviewView
        self.pay_winners = _pay_weekly_winners
        self.resolve_winner_members = _resolve_weekly_winners
        self.manual_id_modal_class = ManualCompetitionIdModal
        self.command = cmd_pay_weekly_winners.__wrapped__.__wrapped__

    def test_payouts_match_competition_places(self):
        self.assertEqual(
            self.payouts,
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

    def test_resolve_weekly_winners_returns_member_pairs(self):
        guild = Mock(spec=discord.Guild)
        member = Mock(spec=discord.Member)

        with patch(
            "ironforgedbot.commands.ingots.weekly_winner_payout_view.validate_playername",
            return_value=(member, "PlayerOne"),
        ):
            result = self.resolve_winner_members(guild, ["PlayerOne"])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].place, 1)
        self.assertEqual(result[0].username, "PlayerOne")
        self.assertIs(result[0].member, member)
        self.assertIsNone(result[0].failure_message)

    def test_resolve_weekly_winners_keeps_valid_winners_when_player_is_not_member(self):
        guild = Mock(spec=discord.Guild)
        first_member = Mock(spec=discord.Member)
        third_member = Mock(spec=discord.Member)

        with patch(
            "ironforgedbot.commands.ingots.weekly_winner_payout_view.validate_playername",
            side_effect=[
                (first_member, "First"),
                ValueError("Missing is not a server member"),
                (third_member, "Third"),
            ],
        ):
            result = self.resolve_winner_members(
                guild,
                ["First", "Missing", "Third"],
            )

        self.assertEqual([winner.place for winner in result], [1, 2, 3])
        self.assertIs(result[0].member, first_member)
        self.assertIsNone(result[1].member)
        self.assertEqual(result[1].failure_message, "Missing is not a server member")
        self.assertIs(result[2].member, third_member)

    def test_resolve_weekly_winners_rejects_duplicate_players(self):
        guild = Mock(spec=discord.Guild)
        member = Mock(spec=discord.Member)

        with patch(
            "ironforgedbot.commands.ingots.weekly_winner_payout_view.validate_playername",
            return_value=(member, "PlayerOne"),
        ):
            with self.assertRaisesRegex(ValueError, "(?i)duplicate"):
                self.resolve_winner_members(guild, ["PlayerOne", "playerone"])

    async def test_pay_weekly_winners_applies_place_awards_and_reason(self):
        mock_session = AsyncMock()
        mock_db = Mock()
        mock_db.get_session.return_value.__aenter__ = AsyncMock(
            return_value=mock_session
        )
        mock_db.get_session.return_value.__aexit__ = AsyncMock(return_value=None)
        service = AsyncMock()
        service.try_add_ingots.side_effect = [
            IngotServiceResponse(True, "Ingots added", 100_100),
            IngotServiceResponse(True, "Ingots added", 50_200),
        ]
        members = [
            self.winner_class(1, "First", Mock(spec=discord.Member, id=101)),
            self.winner_class(2, "Second", Mock(spec=discord.Member, id=102)),
        ]

        with (
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.db",
                mock_db,
            ),
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.create_ingot_service",
                return_value=service,
            ),
        ):
            results = await self.pay_winners(
                competition_id=987,
                competition_name="Weekly spin",
                winners=members,
                admin_discord_id=500,
            )

        self.assertEqual([result.amount for result in results], [100_000, 50_000])
        self.assertEqual(
            service.try_add_ingots.await_args_list[0].args,
            (101, 100_000, 500, "Weekly spin: rank 1"),
        )
        self.assertEqual(
            service.try_add_ingots.await_args_list[1].args,
            (102, 50_000, 500, "Weekly spin: rank 2"),
        )

    async def test_pay_weekly_winners_continues_after_individual_failure(self):
        mock_session = AsyncMock()
        mock_db = Mock()
        mock_db.get_session.return_value.__aenter__ = AsyncMock(
            return_value=mock_session
        )
        mock_db.get_session.return_value.__aexit__ = AsyncMock(return_value=None)
        service = AsyncMock()
        service.try_add_ingots.side_effect = [
            RuntimeError("Temporary database error"),
            IngotServiceResponse(True, "Ingots added", 50_200),
        ]
        members = [
            self.winner_class(1, "First", Mock(spec=discord.Member, id=101)),
            self.winner_class(2, "Second", Mock(spec=discord.Member, id=102)),
        ]

        with (
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.db",
                mock_db,
            ),
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.create_ingot_service",
                return_value=service,
            ),
            patch("ironforgedbot.commands.ingots.weekly_winner_payout_view.logger"),
        ):
            results = await self.pay_winners(
                competition_id=987,
                competition_name="Weekly spin",
                winners=members,
                admin_discord_id=500,
            )

        self.assertFalse(results[0].result.status)
        self.assertTrue(results[1].result.status)
        self.assertEqual(service.try_add_ingots.await_count, 2)

    async def test_pay_weekly_winners_skips_non_members_without_shifting_places(self):
        mock_session = AsyncMock()
        mock_db = Mock()
        mock_db.get_session.return_value.__aenter__ = AsyncMock(
            return_value=mock_session
        )
        mock_db.get_session.return_value.__aexit__ = AsyncMock(return_value=None)
        service = AsyncMock()
        service.try_add_ingots.side_effect = [
            IngotServiceResponse(True, "Ingots added", 100_100),
            IngotServiceResponse(True, "Ingots added", 25_200),
        ]
        winners = [
            self.winner_class(1, "First", Mock(spec=discord.Member, id=101)),
            self.winner_class(
                2,
                "Missing",
                None,
                "Missing is not a server member",
            ),
            self.winner_class(3, "Third", Mock(spec=discord.Member, id=103)),
        ]

        with (
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.db",
                mock_db,
            ),
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.create_ingot_service",
                return_value=service,
            ),
        ):
            results = await self.pay_winners(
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
            [call.args[1] for call in service.try_add_ingots.await_args_list],
            [100_000, 25_000],
        )

    async def test_pay_weekly_winners_does_not_check_changelog_before_payment(self):
        mock_session = AsyncMock()
        mock_db = Mock()
        mock_db.get_session.return_value.__aenter__ = AsyncMock(
            return_value=mock_session
        )
        mock_db.get_session.return_value.__aexit__ = AsyncMock(return_value=None)
        service = AsyncMock()
        service.try_add_ingots.return_value = IngotServiceResponse(
            True,
            "Ingots added",
            100_100,
        )
        member = Mock(spec=discord.Member, id=101)

        with (
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.db",
                mock_db,
            ),
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.create_ingot_service",
                return_value=service,
            ),
        ):
            results = await self.pay_winners(
                competition_id=987,
                competition_name="Weekly spin",
                winners=[self.winner_class(1, "First", member)],
                admin_discord_id=500,
            )

        self.assertTrue(results[0].result.status)
        service.try_add_ingots.assert_awaited_once_with(
            101,
            100_000,
            500,
            "Weekly spin: rank 1",
        )
        mock_session.execute.assert_not_awaited()

    async def test_send_results_preserves_rank_order(self):
        competition = Mock()
        competition.id = 987
        competition.title = "Weekly spin"
        view = self.review_view_class(
            competition=competition,
            winners=["First", "Missing"],
            owner_id=500,
        )
        interaction = Mock()
        interaction.edit_original_response = AsyncMock()
        interaction.followup.send = AsyncMock()
        embed = Mock()

        from ironforgedbot.commands.ingots.weekly_winner_payout_view import (
            WeeklyWinnerPayoutResult,
        )

        payout_results = [
            WeeklyWinnerPayoutResult(
                1,
                "Zed",
                100_000,
                IngotServiceResponse(True, "Ingots added", 100_100),
            ),
            WeeklyWinnerPayoutResult(
                2,
                "Aaron",
                50_000,
                IngotServiceResponse(False, "Not a server member", -1),
            ),
        ]

        with (
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.build_ingot_response_embed",
                return_value=embed,
            ) as build_embed,
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.text_ascii_table",
                return_value="payout table",
            ) as text_ascii_table,
            patch(
                "ironforgedbot.commands.ingots.weekly_winner_payout_view.find_emoji",
                return_value="ingot",
            ),
        ):
            await view._send_results(interaction, payout_results)

        self.assertIn("Add Ingots", build_embed.call_args.args[0])
        self.assertIn("Total Change:", build_embed.call_args.args[1])
        self.assertIn("+100,000", build_embed.call_args.args[1])
        self.assertIn("Weekly spin", build_embed.call_args.args[1])
        rows = text_ascii_table.call_args.args[0]
        self.assertEqual(
            rows,
            [
                [1, "Zed", "+100,000", "100,100"],
                [2, "Aaron", "0", "unknown"],
            ],
        )
        self.assertEqual(
            text_ascii_table.call_args.kwargs["headers"],
            ["Rank", "Member", "Change", "Total"],
        )
        self.assertFalse(interaction.followup.send.call_args.kwargs["ephemeral"])

    def test_review_embed_shows_ranked_names_and_prizes(self):
        competition = Mock()
        competition.id = 123
        competition.title = "Weekly spin"
        view = self.review_view_class(
            competition=competition,
            winners=["First", "Second"],
            owner_id=500,
        )

        embed = view.build_embed()

        self.assertIn("Rank", embed.description)
        self.assertIn("Member", embed.description)
        self.assertIn("Payout", embed.description)
        self.assertIn("First", embed.description)
        self.assertIn("100,000", embed.description)
        self.assertIn("Second", embed.description)
        self.assertIn("50,000", embed.description)

    def test_empty_review_disables_payout(self):
        competition = Mock()
        competition.id = 123
        competition.title = "Weekly spin"
        view = self.review_view_class(
            competition=competition,
            winners=[],
            owner_id=500,
        )

        confirm_button = next(
            child
            for child in view.children
            if isinstance(child, discord.ui.Button)
            and child.custom_id == "weekly_winner_confirm"
        )

        self.assertTrue(confirm_button.disabled)

    async def test_edit_modal_replaces_winner_at_selected_place(self):
        competition = Mock()
        competition.id = 123
        competition.title = "Weekly spin"
        view = self.review_view_class(
            competition=competition,
            winners=["First", "Second"],
            owner_id=500,
        )
        modal = self.edit_modal_class(view=view, place_index=1)
        modal.player_name._value = "Replacement"
        interaction = Mock()
        interaction.guild = Mock(spec=discord.Guild)
        interaction.user.id = 500
        interaction.response = AsyncMock()

        with patch(
            "ironforgedbot.commands.ingots.weekly_winner_payout_view.validate_playername",
            return_value=(Mock(spec=discord.Member), "Replacement"),
        ):
            await modal.on_submit(interaction)

        self.assertEqual(view.winners, ["First", "Replacement"])
        interaction.response.edit_message.assert_awaited_once()

    async def test_command_offers_recent_competitions(self):
        competition = SimpleNamespace(
            id=456,
            title="Weekly spin",
            ends_at=datetime.now(timezone.utc),
        )
        service = AsyncMock()
        service.__aenter__.return_value = service
        service.get_recent_completed_competitions.return_value = [competition]
        interaction = Mock()
        interaction.guild = Mock(spec=discord.Guild)
        interaction.user.id = 500
        interaction.followup = AsyncMock()

        with patch(
            "ironforgedbot.commands.ingots.cmd_pay_weekly_winners.WomCompetitionService",
            return_value=service,
        ):
            await self.command(interaction)

        service.get_recent_completed_competitions.assert_awaited_once_with(limit=5)
        kwargs = interaction.followup.send.call_args.kwargs
        self.assertTrue(kwargs["ephemeral"])
        self.assertIn(
            "five most recently completed",
            interaction.followup.send.call_args.args[0],
        )

    async def test_manual_id_modal_loads_entered_competition(self):
        modal = self.manual_id_modal_class(owner_id=500)
        modal.competition_id_input._value = "789"
        interaction = Mock()
        interaction.user.id = 500
        interaction.response = AsyncMock()

        with patch(
            "ironforgedbot.commands.ingots.cmd_pay_weekly_winners._show_review",
            new_callable=AsyncMock,
        ) as show_review:
            await modal.on_submit(interaction)

        interaction.response.defer.assert_awaited_once_with(ephemeral=True)
        show_review.assert_awaited_once_with(
            interaction,
            789,
            edit_original=False,
        )


if __name__ == "__main__":
    unittest.main()
