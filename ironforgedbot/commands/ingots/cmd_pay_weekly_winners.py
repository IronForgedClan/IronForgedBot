import logging

import discord
import wom

from ironforgedbot.common.logging_utils import log_command_execution
from ironforgedbot.commands.ingots.weekly_winner_payout_view import (
    WeeklyWinnerReviewView,
)
from ironforgedbot.decorators.require_role import require_role
from ironforgedbot.services.wom_competition_service import (
    WomCompetitionService,
    WomCompetitionServiceError,
)
from ironforgedcore.common.roles import ROLE

logger = logging.getLogger(__name__)


async def _get_review_data(
    competition_id: int,
) -> tuple[wom.CompetitionDetail, list[str]]:
    async with WomCompetitionService() as service:
        competition, players = await service.get_competition_results(competition_id)
    return competition, [player.username for player in players]


async def _show_review(
    interaction: discord.Interaction,
    competition_id: int,
    *,
    edit_original: bool,
) -> None:
    try:
        competition, winners = await _get_review_data(competition_id)
    except WomCompetitionServiceError as e:
        if edit_original:
            await interaction.edit_original_response(
                content=f"Unable to load competition: {e}",
                embed=None,
                view=None,
            )
        else:
            await interaction.followup.send(
                f"Unable to load competition: {e}",
                ephemeral=True,
            )
        return

    view = WeeklyWinnerReviewView(
        competition=competition,
        winners=winners,
        owner_id=interaction.user.id,
    )
    if edit_original:
        await interaction.edit_original_response(
            content=None,
            embed=view.build_embed(),
            view=view,
        )
    else:
        await interaction.followup.send(
            embed=view.build_embed(),
            view=view,
            ephemeral=True,
        )


class RecentCompetitionSelect(discord.ui.Select):
    def __init__(self, competitions: list[wom.Competition]):
        self.competitions = competitions
        options = [
            discord.SelectOption(
                label=f"{competition.title}"[:100],
                description=(
                    f"Completed {competition.ends_at.strftime('%Y-%m-%d')} "
                    f"| ID {competition.id}"
                )[:100],
                value=str(competition.id),
            )
            for competition in competitions
        ]
        super().__init__(
            placeholder="Choose a completed competition",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="weekly_winner_competition_select",
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        await _show_review(
            interaction,
            int(self.values[0]),
            edit_original=True,
        )


class ManualCompetitionIdModal(discord.ui.Modal):
    def __init__(self, owner_id: int):
        super().__init__(title="Enter Competition ID")
        self.owner_id = owner_id
        self.competition_id_input = discord.ui.TextInput(
            label="Wise Old Man competition ID",
            min_length=1,
            max_length=12,
            required=True,
        )
        self.add_item(self.competition_id_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.owner_id:
            return await interaction.response.send_message(
                "Only command admin can select this competition.",
                ephemeral=True,
            )
        try:
            competition_id = int(self.competition_id_input.value)
            if competition_id < 1:
                raise ValueError
        except ValueError:
            return await interaction.response.send_message(
                "Enter a positive competition ID.",
                ephemeral=True,
            )

        await interaction.response.defer(ephemeral=True)
        await _show_review(
            interaction,
            competition_id,
            edit_original=False,
        )


class CompetitionSelectionView(discord.ui.View):
    def __init__(self, competitions: list[wom.Competition], owner_id: int):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        if competitions:
            self.add_item(RecentCompetitionSelect(competitions))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Only command admin can select this competition.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(
        label="Enter competition ID",
        style=discord.ButtonStyle.secondary,
        custom_id="weekly_winner_manual_competition",
    )
    async def manual_competition_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await interaction.response.send_modal(ManualCompetitionIdModal(self.owner_id))


@require_role(ROLE.LEADERSHIP, ephemeral=True)
@log_command_execution(logger)
async def cmd_pay_weekly_winners(interaction: discord.Interaction) -> None:
    """Start weekly competition winner payout review from the admin menu."""
    if not interaction.guild:
        return await interaction.followup.send(
            "Unable to access server information.",
            ephemeral=True,
        )

    try:
        async with WomCompetitionService() as service:
            competitions = await service.get_recent_completed_competitions(limit=5)
    except WomCompetitionServiceError as e:
        logger.error(f"Unable to load recent WOM competitions: {e}")
        return await interaction.followup.send(
            f"Unable to load recent competitions: {e}",
            ephemeral=True,
        )

    view = CompetitionSelectionView(competitions, interaction.user.id)
    prompt = (
        "Select one of the five most recently completed competitions "
        "or enter a competition ID."
        if competitions
        else "No completed competitions found. Enter a competition ID to continue."
    )
    await interaction.followup.send(
        prompt,
        view=view,
        ephemeral=True,
    )
