import logging
from typing import Optional

import discord
from discord.ui import View

from ironforgedbot.commands.admin.change_discord_account_view import (
    cmd_change_discord_account,
)
from ironforgedbot.commands.admin.check_activity import cmd_check_activity
from ironforgedbot.commands.admin.check_discrepancies import cmd_check_discrepancies
from ironforgedbot.commands.admin.process_absentees import cmd_process_absentees
from ironforgedbot.commands.admin.refresh_ranks import cmd_refresh_ranks
from ironforgedbot.commands.admin.set_join_date_view import cmd_set_join_date
from ironforgedbot.commands.admin.spin_members_view import SpinMembersView
from ironforgedbot.commands.admin.spin_options import get_botw_options, get_sotw_options
from ironforgedbot.commands.admin.spin_options_modal import SpinOptionsModal
from ironforgedbot.commands.admin.sync_members import cmd_sync_members
from ironforgedbot.commands.admin.view_changelog import cmd_view_changelog
from ironforgedbot.commands.admin.view_logs import cmd_view_logs
from ironforgedbot.commands.admin.view_state import cmd_view_state
from ironforgedbot.commands.ingots.cmd_pay_weekly_winners import (
    cmd_pay_weekly_winners,
)
from ironforgedbot.commands.admin.weekly_spin import post_weekly_spin_result
from ironforgedbot.commands.spin.build_spin_gif import build_spin_gif_file
from ironforgedbot.commands.spin.spin_result_handler import send_spin_result
from ironforgedbot.common.helpers import find_emoji, get_text_channel
from ironforgedbot.common.responses import send_error_response
from ironforgedbot.config import CONFIG
from ironforgedcore.storage import data

logger = logging.getLogger(__name__)


class AdminMenuView(View):
    def __init__(
        self, *, report_channel: discord.TextChannel, timeout: Optional[float] = 180
    ):
        self.report_channel = report_channel
        self.message: Optional[discord.Message] = None

        super().__init__(timeout=timeout)

    async def on_timeout(self) -> None:
        await self.clear_parent()
        return await super().on_timeout()

    async def clear_parent(self):
        if self.message:
            self.message = await self.message.delete()

    @discord.ui.button(
        label="Sync Members",
        style=discord.ButtonStyle.grey,
        custom_id="sync_members",
        emoji="🔁",
        row=0,
    )
    async def member_sync_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_sync_members(interaction, self.report_channel)

    @discord.ui.button(
        label="Member Discrepancy Check",
        style=discord.ButtonStyle.grey,
        custom_id="discrepancy_check",
        emoji="🤖",
        row=0,
    )
    async def member_discrepancy_check_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_check_discrepancies(interaction, self.report_channel)

    @discord.ui.button(
        label="Member Activity Check",
        style=discord.ButtonStyle.grey,
        custom_id="activity_check",
        emoji="🧗",
        row=0,
    )
    async def member_activity_check_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_check_activity(interaction, self.report_channel)

    @discord.ui.button(
        label="Member Rank Check",
        style=discord.ButtonStyle.grey,
        custom_id="rank_check",
        emoji="🤖",
        row=0,
    )
    async def member_rank_check_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_refresh_ranks(interaction, self.report_channel)

    @discord.ui.button(
        label="View Latest Log",
        style=discord.ButtonStyle.blurple,
        custom_id="view_logs",
        emoji="🗃️",
        row=1,
    )
    async def view_logs_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_view_logs(interaction)

    @discord.ui.button(
        label="View Internal State",
        style=discord.ButtonStyle.blurple,
        custom_id="view_state",
        emoji="🧠",
        row=1,
    )
    async def view_state_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_view_state(interaction)

    @discord.ui.button(
        label="View Member Changelog",
        style=discord.ButtonStyle.blurple,
        custom_id="view_changelog",
        emoji="📜",
        row=1,
    )
    async def view_changelog_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_view_changelog(interaction, self.report_channel)

    @discord.ui.button(
        label="Change Discord Account",
        style=discord.ButtonStyle.red,
        custom_id="change_discord_account",
        emoji="🔄",
        row=2,
    )
    async def change_discord_account_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_change_discord_account(interaction, self.report_channel)

    @discord.ui.button(
        label="Set Join Date",
        style=discord.ButtonStyle.red,
        custom_id="set_join_date",
        emoji="📅",
        row=2,
    )
    async def set_join_date_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_set_join_date(interaction, self.report_channel)

    @discord.ui.button(
        label="Process Absentee List",
        style=discord.ButtonStyle.grey,
        custom_id="absentee_list",
        emoji="🚿",
        row=0,
    )
    async def process_absentee_list_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_process_absentees(interaction)

    @discord.ui.button(
        label="Spin SOTW (old)",
        style=discord.ButtonStyle.grey,
        custom_id="spin_sotw_old",
        emoji="🌀",
        row=3,
    )
    async def spin_sotw_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()

        options = get_sotw_options()

        async def on_result(
            interaction: discord.Interaction,
            file: discord.File,
            winner: str,
            _start_ts: int,
            _end_ts: int,
            _options: list[str],
        ) -> None:
            skill = next((s for s in data.SKILLS if s["name"] == winner), None)
            emoji = find_emoji(skill["emoji_key"]) if skill else "🎉"

            await send_spin_result(
                interaction,
                file,
                winner,
                spinning_text="_spinning the next **skill of the week**..._",
                winning_text="_the next **skill of the week** is..._",
                emoji=emoji,
                use_padding=True,
                reactions=["👍", "👎"],
            )

        await interaction.response.send_modal(
            SpinOptionsModal("Spin SOTW (old)", options, on_result)
        )

    @discord.ui.button(
        label="Spin BOTW (old)",
        style=discord.ButtonStyle.grey,
        custom_id="spin_botw_old",
        emoji="🌀",
        row=3,
    )
    async def spin_botw_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()

        options = get_botw_options()

        async def on_result(
            interaction: discord.Interaction,
            file: discord.File,
            winner: str,
            _start_ts: int,
            _end_ts: int,
            _options: list[str],
        ) -> None:
            boss_name = winner.split(" or ")[0]
            boss = next((b for b in data.BOSSES if b["name"] == boss_name), None)
            emoji = find_emoji(boss["emoji_key"]) if boss else "🎉"

            await send_spin_result(
                interaction,
                file,
                winner,
                spinning_text="_spinning the next **boss of the week**..._",
                winning_text="_the next **boss of the week** is..._",
                emoji=emoji,
                use_padding=True,
                reactions=["👍", "👎"],
            )

        await interaction.response.send_modal(
            SpinOptionsModal("Spin BOTW (old)", options, on_result)
        )

    @discord.ui.button(
        label="Spin Custom",
        style=discord.ButtonStyle.grey,
        custom_id="spin_custom",
        emoji="🎲",
        row=3,
    )
    async def spin_custom_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()

        async def on_result(
            interaction: discord.Interaction,
            file: discord.File,
            winner: str,
            _start_ts: int,
            _end_ts: int,
            _options: list[str],
        ) -> None:
            await send_spin_result(
                interaction,
                file,
                winner,
                emoji=None,
                use_padding=False,
                reactions=None,
            )

        await interaction.response.send_modal(
            SpinOptionsModal("Spin Custom", [], on_result)
        )

    @discord.ui.button(
        label="Spin Members",
        style=discord.ButtonStyle.grey,
        custom_id="spin_members",
        emoji="👥",
        row=3,
    )
    async def spin_members_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        view = SpinMembersView()
        await interaction.response.send_message(
            "Select a role to spin members from:", view=view, ephemeral=True
        )
        view.message = await interaction.original_response()

    @discord.ui.button(
        label="Spin SOTW (new)",
        style=discord.ButtonStyle.grey,
        custom_id="spin_sotw_new",
        emoji="🆕",
        row=4,
    )
    async def spin_sotw_new_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()

        target = get_text_channel(interaction.guild, CONFIG.BOTW_SOTW_CHANNEL_ID)
        if target is None:
            return await send_error_response(
                interaction, "Spinning channel not configured."
            )

        options = get_sotw_options()

        async def on_result(
            interaction: discord.Interaction,
            file: discord.File,
            winner: str,
            start_ts: int,
            end_ts: int,
            submitted_options: list[str],
        ) -> None:
            await post_weekly_spin_result(
                target, "sotw", submitted_options, file, winner, start_ts, end_ts
            )

        await interaction.response.send_modal(
            SpinOptionsModal("Spin SOTW (new)", options, on_result)
        )

    @discord.ui.button(
        label="Spin BOTW (new)",
        style=discord.ButtonStyle.grey,
        custom_id="spin_botw_new",
        emoji="🆕",
        row=4,
    )
    async def spin_botw_new_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()

        target = get_text_channel(interaction.guild, CONFIG.BOTW_SOTW_CHANNEL_ID)
        if target is None:
            return await send_error_response(
                interaction, "Spinning channel not configured."
            )

        options = get_botw_options()

        async def on_result(
            interaction: discord.Interaction,
            file: discord.File,
            winner: str,
            start_ts: int,
            end_ts: int,
            submitted_options: list[str],
        ) -> None:
            await post_weekly_spin_result(
                target, "botw", submitted_options, file, winner, start_ts, end_ts
            )

        await interaction.response.send_modal(
            SpinOptionsModal("Spin BOTW (new)", options, on_result)
        )

    @discord.ui.button(
        label="Pay BOTW/SOTW Winners",
        style=discord.ButtonStyle.success,
        custom_id="pay_weekly_winners",
        emoji="🤑",
        row=4,
    )
    async def pay_weekly_winners_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self.clear_parent()
        await cmd_pay_weekly_winners(interaction)
