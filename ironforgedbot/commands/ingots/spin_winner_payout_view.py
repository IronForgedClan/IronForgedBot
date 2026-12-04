import asyncio
import io
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import discord
from sqlalchemy import select

from ironforgedbot.common.helpers import find_emoji, validate_playername
from ironforgedbot.common.responses import build_ingot_response_embed
from ironforgedbot.common.text_formatters import (
    text_ascii_table,
    text_bold,
    text_h2,
    text_italic,
)
from ironforgedbot.config import CONFIG
from ironforgedbot.services.service_factory import create_ingot_service
from ironforgedcore.common.normalize import normalize_discord_string
from ironforgedcore.database import db
from ironforgedcore.models.changelog import ChangeType, Changelog
from ironforgedcore.services.ingot_service import IngotServiceResponse

logger = logging.getLogger(__name__)
_SPIN_WINNER_PAYOUT_LOCK = asyncio.Lock()

PAYOUTS = (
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
)


@dataclass
class SpinWinnerPayoutResult:
    place: int
    username: str
    amount: int
    result: IngotServiceResponse


def _resolve_winner_members(
    guild: discord.Guild, winners: list[str]
) -> list[tuple[str, discord.Member]]:
    if not winners:
        raise ValueError("Competition has no winners to pay")
    if len(winners) > len(PAYOUTS):
        raise ValueError(f"Cannot pay more than {len(PAYOUTS)} winners")

    resolved = []
    seen_names = set()
    for username in winners:
        try:
            member, normalized_name = validate_playername(
                guild, username, must_be_member=True
            )
        except (ReferenceError, ValueError) as e:
            raise ValueError(str(e)) from e
        if member is None:
            raise ValueError(f"{username} is not a guild member")

        duplicate_key = normalize_discord_string(normalized_name).casefold()
        if duplicate_key in seen_names:
            raise ValueError(f"Duplicate winner: {normalized_name}")
        seen_names.add(duplicate_key)
        resolved.append((normalized_name, member))

    return resolved


async def _pay_winners(
    *,
    competition_id: int,
    winners: list[tuple[str, discord.Member]],
    admin_discord_id: int,
) -> list[SpinWinnerPayoutResult]:
    results = []
    async with _SPIN_WINNER_PAYOUT_LOCK:
        async with db.get_session() as session:
            service = create_ingot_service(session)
            for place, (username, member) in enumerate(winners, start=1):
                amount = PAYOUTS[place - 1]
                ordinal = f"{place}{'st' if place == 1 else 'nd' if place == 2 else 'rd' if place == 3 else 'th'}"
                reason = f"Weekly spin competition {competition_id}: {ordinal} place"
                existing_payment = await session.execute(
                    select(Changelog.id).where(
                        Changelog.change_type == ChangeType.ADD_INGOTS,
                        Changelog.comment == reason,
                    )
                )
                if existing_payment.scalars().first() is not None:
                    logger.info(
                        f"Skipping duplicate payout for competition {competition_id}, place {place}"
                    )
                    result = IngotServiceResponse(False, "Already paid", -1)
                else:
                    try:
                        result = await service.try_add_ingots(
                            member.id,
                            amount,
                            admin_discord_id,
                            reason,
                        )
                    except Exception as e:
                        logger.exception(
                            f"Failed to pay {username} for competition {competition_id}"
                        )
                        result = IngotServiceResponse(False, str(e), -1)
                if not isinstance(result, IngotServiceResponse):
                    result = IngotServiceResponse(
                        False,
                        "Unexpected ingot service response",
                        -1,
                    )
                results.append(
                    SpinWinnerPayoutResult(
                        place=place,
                        username=username,
                        amount=amount,
                        result=result,
                    )
                )

    return results


class WinnerPlaceSelect(discord.ui.Select):
    def __init__(self, view: "SpinWinnerReviewView"):
        self.review_view = view
        options = [
            discord.SelectOption(
                label=f"Place {place}: {username}"[:100],
                value=str(place - 1),
            )
            for place, username in enumerate(view.winners, start=1)
        ]
        super().__init__(
            placeholder="Select placement to edit",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="spin_winner_place_select",
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.review_view.owner_id:
            return await interaction.response.send_message(
                "Only command admin can edit these winners.",
                ephemeral=True,
            )
        place_index = int(self.values[0])
        modal = SpinWinnerEditModal(
            view=self.review_view,
            place_index=place_index,
        )
        await interaction.response.send_modal(modal)


class SpinWinnerEditModal(discord.ui.Modal):
    def __init__(self, *, view: "SpinWinnerReviewView", place_index: int):
        super().__init__(title=f"Edit place {place_index + 1}")
        self.review_view = view
        self.place_index = place_index
        self.player_name = discord.ui.TextInput(
            label="RuneScape name",
            default=view.winners[place_index],
            min_length=1,
            max_length=12,
            required=True,
        )
        self.add_item(self.player_name)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.review_view.owner_id:
            return await interaction.response.send_message(
                "Only command admin can edit these winners.",
                ephemeral=True,
            )
        if not interaction.guild:
            return await interaction.response.send_message(
                "Unable to access server members.",
                ephemeral=True,
            )
        try:
            member, username = validate_playername(
                interaction.guild,
                self.player_name.value,
                must_be_member=True,
            )
        except (ReferenceError, ValueError) as e:
            return await interaction.response.send_message(str(e), ephemeral=True)
        if member is None:
            return await interaction.response.send_message(
                "Player is not a server member.",
                ephemeral=True,
            )

        self.review_view.winners[self.place_index] = username
        await interaction.response.edit_message(
            embed=self.review_view.build_embed(),
            view=self.review_view,
        )


class SpinWinnerReviewView(discord.ui.View):
    def __init__(
        self,
        *,
        competition: Any,
        winners: list[str],
        owner_id: int,
    ):
        super().__init__(timeout=300)
        self.competition = competition
        self.winners = winners[: len(PAYOUTS)]
        self.owner_id = owner_id
        self.processing = False
        if self.winners:
            self.winner_select = WinnerPlaceSelect(self)
            self.add_item(self.winner_select)
        else:
            for child in self.children:
                if getattr(child, "custom_id", None) == "spin_winner_confirm":
                    child.disabled = True

    def build_embed(self) -> discord.Embed:
        title = getattr(self.competition, "title", "Wise Old Man competition")
        competition_id = getattr(self.competition, "id", "unknown")
        winners_table = (
            text_ascii_table(
                [
                    [str(rank), username, f"{PAYOUTS[rank - 1]:,} ingots"]
                    for rank, username in enumerate(self.winners, start=1)
                ],
                headers=["Rank", "Member", "Payout"],
                wrap_widths=[None, None, None],
                colalign=("right", "left", "right"),
            )
            if self.winners
            else "No participants found."
        )
        description = (
            f"Competition: **{title}** (`{competition_id}`)\n\n"
            + winners_table
            + "\n\nEdit placements before confirming payout."
        )
        return build_ingot_response_embed("Review Spin Winner Payout", description)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Only command admin can use this review.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(
        label="Confirm payout",
        style=discord.ButtonStyle.success,
        custom_id="spin_winner_confirm",
        row=1,
    )
    async def confirm_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        if self.processing:
            return await interaction.response.send_message(
                "Payout is already processing.",
                ephemeral=True,
            )
        if not interaction.guild:
            return await interaction.response.send_message(
                "Unable to access server members.",
                ephemeral=True,
            )

        try:
            resolved_winners = _resolve_winner_members(interaction.guild, self.winners)
        except ValueError as e:
            return await interaction.response.send_message(str(e), ephemeral=True)

        self.processing = True
        button.disabled = True
        for item in self.children:
            item.disabled = True
        await interaction.response.defer()

        try:
            results = await _pay_winners(
                competition_id=self.competition.id,
                winners=resolved_winners,
                admin_discord_id=interaction.user.id,
            )
            await self._send_results(interaction, results)
            self.stop()
        except Exception:
            logger.exception(
                f"Failed to pay winners for competition {self.competition.id}"
            )
            self.processing = False
            await interaction.edit_original_response(
                content="Payout failed. Check logs before retrying.",
                embed=None,
                view=self,
            )

    @discord.ui.button(
        label="Cancel",
        style=discord.ButtonStyle.secondary,
        custom_id="spin_winner_cancel",
        row=1,
    )
    async def cancel_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await interaction.response.edit_message(
            content="Spin winner payout cancelled.",
            embed=None,
            view=None,
        )
        self.stop()

    async def _send_results(
        self,
        interaction: discord.Interaction,
        results: list[SpinWinnerPayoutResult],
    ) -> None:
        successful_total = sum(
            result.amount for result in results if result.result.status
        )
        rows = [
            [
                f"{result.place}. {result.username}",
                (
                    f"+{result.amount:,}"
                    if result.result.status
                    else "Skipped" if result.result.message == "Already paid" else "0"
                ),
                (
                    f"{result.result.new_total:,}"
                    if result.result.new_total >= 0
                    else "unknown"
                ),
            ]
            for result in results
        ]
        table = text_ascii_table(
            rows,
            headers=["Member", "Change", "Total"],
            wrap_widths=[None, None, None],
            colalign=("left", "right", "right"),
            code_block=False,
        )
        result_title = f"{find_emoji('Ingot')} Spin Winner Payout"
        result_content = (
            f"Competition: {self.competition.title} (`{self.competition.id}`)\n\n"
            f"{text_bold('Total Paid:')} {successful_total:,}\n"
            f"{text_bold('Reason:')} {text_italic('Weekly spin competition winners')}"
        )

        await interaction.edit_original_response(
            content="Payout complete. Results follow.",
            embed=None,
            view=None,
        )
        if len(rows) >= 9:
            result_file = discord.File(
                fp=io.BytesIO(table.encode("utf-8")),
                description="Spin winner ingot payout result",
                filename=f"spin_winner_payout_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            )
            await interaction.followup.send(
                f"{text_h2(result_title)}{result_content}",
                file=result_file,
                ephemeral=True,
            )
            return

        embed = build_ingot_response_embed(result_title, result_content)
        embed.add_field(
            name="",
            value=text_ascii_table(
                rows,
                headers=["Member", "Change", "Total"],
                wrap_widths=[None, None, None],
                colalign=("left", "right", "right"),
            ),
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
