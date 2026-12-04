import unittest
from unittest.mock import AsyncMock, patch

from ironforgedcore.common.ranks import RANK
from ironforgedcore.common.roles import ROLE
from ironforgedcore.models.member import Member
from tests.helpers import (
    create_mock_discord_interaction,
    create_test_member,
    create_test_db_member,
    setup_database_service_mocks,
    assert_embed_structure,
    mock_require_role,
)

with patch("ironforgedbot.decorators.require_role.require_role", mock_require_role):
    from ironforgedbot.commands.ingots.cmd_view_ingots import cmd_view_ingots


class TestCmdViewIngots(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.test_user = create_test_member("TestUser", [ROLE.MEMBER])
        self.interaction = create_mock_discord_interaction(user=self.test_user)

        self.sample_member = create_test_db_member(
            nickname="TestUser",
            discord_id=12345,
            rank=RANK.IRON,
            ingots=1000,
            id="test-member-id",
        )

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_success_self(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (self.test_user, "TestUser")
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = self.sample_member

        await cmd_view_ingots(self.interaction, None)

        mock_validate.assert_called_once_with(self.interaction.guild, "TestUser")
        mock_member_service.get_member_by_nickname.assert_called_once_with("TestUser")

        embed = assert_embed_structure(self, self.interaction)
        self.assertIn(":Ingot: Ingots", embed.title)
        self.assertEqual(
            embed.thumbnail.url,
            "https://oldschool.runescape.wiki/images/Vault.png",
        )

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_success_other_player(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        other_user = create_test_member("OtherUser", [ROLE.MEMBER])
        other_member = create_test_db_member(
            nickname="OtherUser", discord_id=67890, rank=RANK.MITHRIL, ingots=5000
        )

        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (other_user, "OtherUser")
        mock_get_rank.return_value = RANK.MITHRIL
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = other_member

        await cmd_view_ingots(self.interaction, "OtherUser")

        mock_validate.assert_called_once_with(self.interaction.guild, "OtherUser")
        mock_member_service.get_member_by_nickname.assert_called_once_with("OtherUser")

        sent_embed = self.interaction.followup.send.call_args.kwargs["embed"]
        self.assertIn(":Ingot: Ingots", sent_embed.title)
        self.assertEqual(len(sent_embed.fields), 3)

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.send_error_response")
    async def test_cmd_view_ingots_member_not_found(
        self, mock_send_error, mock_validate, mock_member_service_class, mock_db
    ):
        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_validate.return_value = (self.test_user, "UnknownUser")

        mock_member_service.get_member_by_nickname.return_value = None

        await cmd_view_ingots(self.interaction, "UnknownUser")

        mock_send_error.assert_called_once_with(
            self.interaction, "Member 'UnknownUser' could not be found."
        )

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.send_error_response")
    async def test_cmd_view_ingots_validation_error(
        self, mock_send_error, mock_validate
    ):
        mock_validate.side_effect = Exception("Invalid player name")

        await cmd_view_ingots(self.interaction, "BadName")

        mock_send_error.assert_called_once_with(self.interaction, "Invalid player name")

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_embed_fields(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (self.test_user, "TestUser")
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = self.sample_member

        await cmd_view_ingots(self.interaction, "TestUser")

        sent_embed = self.interaction.followup.send.call_args.kwargs["embed"]

        self.assertEqual(len(sent_embed.fields), 3)
        self.assertEqual(sent_embed.fields[0].name, "Member")
        self.assertIn("TestUser", sent_embed.fields[0].value)
        self.assertEqual(sent_embed.fields[1].name, "Balance")
        self.assertEqual(sent_embed.fields[1].value, ":Ingot: 1,000")
        self.assertEqual(sent_embed.fields[2].name, "Last Transaction")
        self.assertEqual(sent_embed.fields[2].value, "No transactions found")

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_large_ingot_formatting(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        large_ingot_member = Member(
            id="large-member-id",
            discord_id=12345,
            active=True,
            nickname="LargeUser",
            ingots=1_234_567,
            rank=RANK.IRON,
        )

        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (self.test_user, "LargeUser")
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = large_ingot_member

        await cmd_view_ingots(self.interaction, "LargeUser")

        sent_embed = self.interaction.followup.send.call_args.kwargs["embed"]
        balance_field = sent_embed.fields[1]
        self.assertEqual(balance_field.value, ":Ingot: 1,234,567")

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_uses_validated_player_not_display_name(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        """Test that the validated player name is used for DB lookup, not display name."""
        discord_member = create_test_member("Display Name With Spaces", [ROLE.MEMBER])
        validated_player_name = "ValidatedName"

        db_member = create_test_db_member(
            nickname=validated_player_name,
            discord_id=12345,
            rank=RANK.IRON,
            ingots=1000,
        )

        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (discord_member, validated_player_name)
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = db_member

        await cmd_view_ingots(self.interaction, "some input")

        mock_member_service.get_member_by_nickname.assert_called_once_with(
            validated_player_name
        )

        sent_embed = self.interaction.followup.send.call_args.kwargs["embed"]
        member_field = sent_embed.fields[0]
        self.assertEqual(member_field.name, "Member")
        self.assertIn("Display Name With Spaces", member_field.value)

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_with_transactions(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        """Test that transactions are displayed when available."""
        from datetime import datetime, timezone
        from ironforgedbot.common.helpers import datetime_to_discord_relative
        from ironforgedcore.models.changelog import Changelog, ChangeType

        comments = [
            "Adding ingots",
            "Purchase raffle tickets",
            "LongReason1",
            "LongReason2",
            "LongReason3",
        ]
        comments = [comment + ("x" * (255 - len(comment))) for comment in comments]
        mock_transactions = [
            Changelog(
                id=index,
                member_id="test-member-id",
                admin_id="admin-id",
                change_type=(
                    ChangeType.ADD_INGOTS if index % 2 else ChangeType.REMOVE_INGOTS
                ),
                previous_value=str(1000 + (index - 1) * 100),
                new_value=str(1000 + (index - 1) * 100 + (100 if index % 2 else -50)),
                comment=comment,
                timestamp=datetime(2026, 1, 6 - index, tzinfo=timezone.utc),
            )
            for index, comment in enumerate(comments, start=1)
        ]

        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = (
            mock_transactions
        )
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (self.test_user, "TestUser")
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = self.sample_member

        await cmd_view_ingots(self.interaction, "TestUser")

        sent_embeds = self.interaction.followup.send.call_args.kwargs["embeds"]
        self.assertEqual(len(sent_embeds), 2)
        summary_embed, transaction_embed = sent_embeds

        self.assertEqual(len(summary_embed.fields), 3)
        self.assertEqual(transaction_embed.title, "Recent Transactions")
        self.assertEqual(summary_embed.fields[2].name, "Last Transaction")
        self.assertEqual(
            summary_embed.fields[2].value,
            datetime_to_discord_relative(mock_transactions[0].timestamp, "R"),
        )

        transaction_description = transaction_embed.description
        self.assertIn("Date", transaction_description)
        self.assertIn("Change", transaction_description)
        self.assertIn("Reason", transaction_description)
        self.assertIn("2026-01-05", transaction_description)
        self.assertIn("+100", transaction_description)
        self.assertIn("Adding ingots", transaction_description)
        self.assertIn("-50", transaction_description)
        self.assertIn("Purchase raffle tickets", transaction_description)
        compact_description = "".join(transaction_description.split())
        for comment in comments:
            self.assertIn("".join(comment.split()), compact_description)
        self.assertLessEqual(len(transaction_description), 4096)
        self.assertLessEqual(sum(map(len, sent_embeds)), 6000)

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_no_transactions(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        """Test that an empty transaction history gets a fallback value."""
        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (self.test_user, "TestUser")
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""

        mock_member_service.get_member_by_nickname.return_value = self.sample_member

        await cmd_view_ingots(self.interaction, "TestUser")

        sent_embed = self.interaction.followup.send.call_args.kwargs["embed"]

        self.assertEqual(len(sent_embed.fields), 3)
        self.assertEqual(sent_embed.fields[0].name, "Member")
        self.assertEqual(sent_embed.fields[1].name, "Balance")
        self.assertEqual(sent_embed.fields[2].name, "Last Transaction")
        self.assertEqual(sent_embed.fields[2].value, "No transactions found")

    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.db")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.MemberService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.ChangelogService")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.validate_playername")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.get_rank_from_member")
    @patch("ironforgedbot.commands.ingots.cmd_view_ingots.find_emoji")
    async def test_cmd_view_ingots_passes_joined_date_to_changelog_service(
        self,
        mock_find_emoji,
        mock_get_rank,
        mock_validate,
        mock_changelog_service_class,
        mock_member_service_class,
        mock_db,
    ):
        """Test that latest_ingot_transactions is called with the member's joined_date."""
        from datetime import datetime, timezone

        joined = datetime(2025, 3, 15, 0, 0, 0, tzinfo=timezone.utc)
        member_with_join = create_test_db_member(
            nickname="TestUser",
            discord_id=12345,
            rank=RANK.IRON,
            ingots=1000,
            id="test-member-id",
        )
        member_with_join.joined_date = joined

        mock_db_session, mock_member_service = setup_database_service_mocks(
            mock_db, mock_member_service_class
        )
        mock_changelog_service = AsyncMock()
        mock_changelog_service.latest_ingot_transactions.return_value = []
        mock_changelog_service_class.return_value = mock_changelog_service

        mock_validate.return_value = (self.test_user, "TestUser")
        mock_get_rank.return_value = RANK.IRON
        mock_find_emoji.side_effect = lambda x: f":{x}:" if x else ""
        mock_member_service.get_member_by_nickname.return_value = member_with_join

        await cmd_view_ingots(self.interaction, "TestUser")

        mock_changelog_service.latest_ingot_transactions.assert_called_once_with(
            discord_id=12345, quantity=5, after=joined
        )

    def test_format_transaction_with_none_comment(self):
        """Test format_transaction handles None comment as an empty string."""
        from datetime import datetime, timezone
        from ironforgedcore.models.changelog import Changelog, ChangeType
        from ironforgedbot.commands.ingots.cmd_view_ingots import format_transaction

        changelog = Changelog(
            id=1,
            member_id="test-id",
            admin_id=None,
            change_type=ChangeType.ADD_INGOTS,
            previous_value="0",
            new_value="100",
            comment=None,
            timestamp=datetime.now(timezone.utc),
        )

        result = format_transaction(changelog)

        self.assertEqual(result, [changelog.timestamp.strftime("%Y-%m-%d"), "+100", ""])

    def test_format_transaction_add_ingots(self):
        """Test format_transaction with ADD_INGOTS."""
        from datetime import datetime, timezone
        from ironforgedcore.models.changelog import Changelog, ChangeType
        from ironforgedbot.commands.ingots.cmd_view_ingots import format_transaction

        changelog = Changelog(
            id=1,
            member_id="test-id",
            admin_id="admin-id",
            change_type=ChangeType.ADD_INGOTS,
            previous_value="1000",
            new_value="1500",
            comment="Adding ingots",
            timestamp=datetime.now(timezone.utc),
        )

        result = format_transaction(changelog)

        self.assertEqual(
            result,
            [changelog.timestamp.strftime("%Y-%m-%d"), "+500", "Adding ingots"],
        )

    def test_format_transaction_remove_ingots(self):
        """Test format_transaction with REMOVE_INGOTS."""
        from datetime import datetime, timezone
        from ironforgedcore.models.changelog import Changelog, ChangeType
        from ironforgedbot.commands.ingots.cmd_view_ingots import format_transaction

        changelog = Changelog(
            id=1,
            member_id="test-id",
            admin_id="admin-id",
            change_type=ChangeType.REMOVE_INGOTS,
            previous_value="1000",
            new_value="750",
            comment="Purchase raffle tickets",
            timestamp=datetime.now(timezone.utc),
        )

        result = format_transaction(changelog)

        self.assertEqual(
            result,
            [
                changelog.timestamp.strftime("%Y-%m-%d"),
                "-250",
                "Purchase raffle tickets",
            ],
        )

    def test_format_transaction_with_none_values(self):
        """Test format_transaction handles None values correctly."""
        from datetime import datetime, timezone
        from ironforgedcore.models.changelog import Changelog, ChangeType
        from ironforgedbot.commands.ingots.cmd_view_ingots import format_transaction

        changelog = Changelog(
            id=1,
            member_id="test-id",
            admin_id="admin-id",
            change_type=ChangeType.ADD_INGOTS,
            previous_value=None,
            new_value="100",
            comment="Adding ingots",
            timestamp=datetime.now(timezone.utc),
        )

        result = format_transaction(changelog)

        self.assertEqual(
            result,
            [changelog.timestamp.strftime("%Y-%m-%d"), "+100", "Adding ingots"],
        )
