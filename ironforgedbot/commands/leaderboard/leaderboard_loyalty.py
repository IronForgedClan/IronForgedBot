import calendar
from datetime import date, datetime, timezone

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


def _add_months(start_date: date, months: int) -> date:
    month_index = start_date.month - 1 + months
    year = start_date.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def format_tenure(joined_date: date | None, today: date | None = None) -> str:
    if joined_date is None:
        return "Unknown"

    if today is None:
        today = datetime.now(tz=timezone.utc).date()
    if joined_date >= today:
        return "0d"

    total_months = (
        (today.year - joined_date.year) * 12 + today.month - joined_date.month
    )
    last_month_anniversary = _add_months(joined_date, total_months)
    if last_month_anniversary > today:
        total_months -= 1
        last_month_anniversary = _add_months(joined_date, total_months)

    years, months = divmod(total_months, 12)
    remaining_days = (today - last_month_anniversary).days
    parts = []

    if years:
        parts.append(f"{years}y")
    if months:
        parts.append(f"{months}mo")
    if remaining_days or not parts:
        parts.append(f"{remaining_days}d")

    return " ".join(parts)


def _format_loyalty_entry(entry: LeaderboardEntry) -> str:
    joined_date = date.fromisoformat(entry.detail) if entry.detail else None
    return format_tenure(joined_date)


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
