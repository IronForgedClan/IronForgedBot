import asyncio
import logging
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from ironforgedcore.services.ingot_service import IngotServiceResponse
from ironforgedcore.services.service_factory import create_ingot_service

logger = logging.getLogger(__name__)
_WEEKLY_WINNER_PAYOUT_LOCK = asyncio.Lock()

WEEKLY_WINNER_PAYOUTS = (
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
class WeeklyWinnerPayoutResult:
    place: int
    username: str
    amount: int
    result: IngotServiceResponse


@dataclass
class WeeklyCompetitionWinner:
    place: int
    username: str
    discord_id: int | None
    failure_message: str | None = None


class WeeklyWinnerPayoutService:
    def __init__(self, session: AsyncSession):
        self._ingot_service = create_ingot_service(session)

    async def pay_weekly_winners(
        self,
        *,
        competition_id: int,
        competition_name: str,
        winners: list[WeeklyCompetitionWinner],
        admin_discord_id: int,
    ) -> list[WeeklyWinnerPayoutResult]:
        results = []
        async with _WEEKLY_WINNER_PAYOUT_LOCK:
            for winner in winners:
                amount = WEEKLY_WINNER_PAYOUTS[winner.place - 1]
                if winner.discord_id is None:
                    result = IngotServiceResponse(
                        False,
                        winner.failure_message or "Member could not be found",
                        -1,
                    )
                else:
                    reason = f"{competition_name}: rank {winner.place}"
                    try:
                        result = await self._ingot_service.try_add_ingots(
                            winner.discord_id,
                            amount,
                            admin_discord_id,
                            reason,
                        )
                    except Exception as e:
                        logger.exception(
                            f"Failed to pay {winner.username} "
                            f"for competition {competition_id}"
                        )
                        result = IngotServiceResponse(False, str(e), -1)
                    if not isinstance(result, IngotServiceResponse):
                        result = IngotServiceResponse(
                            False,
                            "Unexpected ingot service response",
                            -1,
                        )

                results.append(
                    WeeklyWinnerPayoutResult(
                        place=winner.place,
                        username=winner.username,
                        amount=amount,
                        result=result,
                    )
                )

        return results
