from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from ironforgedbot.config import CONFIG
from ironforgedbot.commands.leaderboard.leaderboard_types import (
    LeaderboardConfig,
    LeaderboardEntry,
)
from ironforgedbot.services.service_factory import create_member_service


async def fetch_loyalty(session: AsyncSession) -> list[LeaderboardEntry]:
    member_service = create_member_service(session)
    members = await member_service.get_all_active_members(include_prospects=False)
    today = datetime.now(tz=timezone.utc).date()
    entries = []

    for member in members:
        joined_date = member.joined_date
        if joined_date is None:
            tenure_days = -1
            joined_date_display = None
        else:
            if joined_date.tzinfo is None:
                joined_date = joined_date.replace(tzinfo=timezone.utc)
            else:
                joined_date = joined_date.astimezone(timezone.utc)
            tenure_days = max((today - joined_date.date()).days, 0)
            joined_date_display = joined_date.strftime("%Y-%m-%d")

        entries.append(
            LeaderboardEntry(
                discord_id=member.discord_id,
                nickname=member.nickname,
                value=tenure_days,
                detail=joined_date_display,
            )
        )

    return entries


def format_tenure_days(days: int) -> str:
    if days < 0:
        return "Unknown"

    years, remaining_days = divmod(days, 365)
    months, remaining_days = divmod(remaining_days, 30)
    parts = []

    if years:
        parts.append(f"{years}y")
    if months:
        parts.append(f"{months}mo")
    if remaining_days or not parts:
        parts.append(f"{remaining_days}d")

    return " ".join(parts)


def _format_loyalty_entry(entry: LeaderboardEntry) -> str:
    return format_tenure_days(entry.value)


LOYALTY_LEADERBOARD = LeaderboardConfig(
    title=":trophy: Loyalty Leaderboard",
    description=(
        "Members ranked by how long they have been a continuous member of the clan.\n\n"
        f"-# If your join date is wrong please create a ticket in "
        f"<#{CONFIG.CREATE_TICKET_CHANNEL_ID}>."
    ),
    column_header="Tenure",
    emoji=None,
    sort_key=lambda entry: entry.value,
    value_formatter=_format_loyalty_entry,
    fetcher=fetch_loyalty,
    detail_header="Joined",
)
