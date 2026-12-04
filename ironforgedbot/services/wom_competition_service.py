import asyncio
import logging
import os
from datetime import datetime, timezone
import time

import wom

logger = logging.getLogger(__name__)

WINNER_COUNT = 10
RECENT_COMPETITIONS_CACHE_TTL_SECONDS = 300
WOM_RATE_LIMIT_COOLDOWN_SECONDS = 60

_RECENT_COMPETITIONS_CACHE: dict[
    tuple[int, int], tuple[float, list[wom.Competition]]
] = {}
_RECENT_COMPETITIONS_LOCK = asyncio.Lock()
_RECENT_COMPETITIONS_RATE_LIMIT_UNTIL: dict[int, float] = {}


class WomCompetitionServiceError(Exception):
    pass


class WomCompetitionService:
    def __init__(self):
        api_key = os.getenv("WOM_API_KEY", "")
        if not api_key:
            raise WomCompetitionServiceError("WOM_API_KEY not configured")

        try:
            self.group_id = int(os.getenv("WOM_GROUP_ID", "0"))
        except ValueError as e:
            raise WomCompetitionServiceError("WOM_GROUP_ID must be an integer") from e
        if self.group_id < 1:
            raise WomCompetitionServiceError("WOM_GROUP_ID must be positive")

        self._client = wom.Client(api_key=api_key, user_agent="IronForged")
        self._started = False

    async def __aenter__(self) -> "WomCompetitionService":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    async def _ensure_started(self) -> None:
        if not self._started:
            try:
                await self._client.start()
            except Exception as e:
                raise WomCompetitionServiceError(
                    f"Failed to start WOM client: {e}"
                ) from e
            self._started = True

    async def close(self) -> None:
        if self._started:
            try:
                await self._client.close()
            except Exception as e:
                logger.warning(f"Error closing WOM competition client: {e}")
            finally:
                self._started = False

    async def get_recent_completed_competitions(
        self, limit: int = 5
    ) -> list[wom.Competition]:
        if limit < 1:
            return []

        cache_key = (self.group_id, limit)
        async with _RECENT_COMPETITIONS_LOCK:
            cached_entry = _RECENT_COMPETITIONS_CACHE.get(cache_key)
            if cached_entry and cached_entry[0] > time.monotonic():
                return list(cached_entry[1])

            self._raise_if_rate_limited()

            await self._ensure_started()
            try:
                # WOM's group competitions endpoint returns the full list and
                # ignores pagination parameters. Fetch once; repeated offsets
                # only repeat the same request and trigger rate limits.
                result = await self._client.groups.get_competitions(self.group_id)
            except Exception as e:
                message = self._wom_error_message("get group competitions", e)
                raise WomCompetitionServiceError(message) from e
            if not result.is_ok:
                error = result.unwrap_err()
                raise WomCompetitionServiceError(
                    self._wom_error_message("get group competitions", error)
                )

            now = datetime.now(timezone.utc)
            completed = [
                competition
                for competition in result.unwrap()
                if self._as_utc(competition.ends_at) <= now
            ]
            completed.sort(
                key=lambda competition: self._as_utc(competition.ends_at),
                reverse=True,
            )
            recent = completed[:limit]
            _RECENT_COMPETITIONS_CACHE[cache_key] = (
                time.monotonic() + RECENT_COMPETITIONS_CACHE_TTL_SECONDS,
                recent,
            )
            return list(recent)

    async def get_competition_results(
        self, competition_id: int
    ) -> tuple[wom.CompetitionDetail, list[wom.Player]]:
        self._raise_if_rate_limited()
        await self._ensure_started()

        try:
            result = await self._client.competitions.get_details(competition_id)
        except Exception as e:
            raise WomCompetitionServiceError(
                self._wom_error_message("get competition details", e)
            ) from e
        if not result.is_ok:
            error = result.unwrap_err()
            raise WomCompetitionServiceError(
                self._wom_error_message("get competition details", error)
            )

        competition = result.unwrap()
        if self._as_utc(competition.ends_at) > datetime.now(timezone.utc):
            raise WomCompetitionServiceError("Competition has not finished")
        if competition.group_id != self.group_id:
            raise WomCompetitionServiceError(
                "Competition does not belong to the configured group"
            )

        participations = competition.participations
        ranked_participations = sorted(
            participations,
            key=self._participation_score,
            reverse=True,
        )
        winners = [participation.player for participation in ranked_participations]
        return competition, winners[:WINNER_COUNT]

    def _wom_error_message(self, operation: str, error: Exception) -> str:
        if getattr(error, "status", None) == 429:
            logger.warning(f"WOM rate limit while trying to {operation}: {error}")
            _RECENT_COMPETITIONS_RATE_LIMIT_UNTIL[self.group_id] = (
                time.monotonic() + WOM_RATE_LIMIT_COOLDOWN_SECONDS
            )
            return "WOM API rate limit reached. Wait before trying again."
        return f"Failed to {operation}: {error}"

    def _raise_if_rate_limited(self) -> None:
        cooldown_until = _RECENT_COMPETITIONS_RATE_LIMIT_UNTIL.get(self.group_id, 0)
        if cooldown_until > time.monotonic():
            raise WomCompetitionServiceError(
                "WOM API rate limit reached. Wait before trying again."
            )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def _participation_score(
        participation: wom.CompetitionParticipationDetail,
    ) -> int:
        deltas = getattr(participation, "deltas", None) or []
        if deltas:
            total_delta = next(
                (delta for delta in deltas if delta.metric == "total"),
                None,
            )
            if total_delta is not None:
                return total_delta.values.gained
            return sum(delta.values.gained for delta in deltas)

        progress = getattr(participation, "progress", None)
        return progress.gained if progress is not None else 0
