import asyncio
import os
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import wom

from ironforgedbot.services.wom_competition_service import (
    WomCompetitionService,
    WomCompetitionServiceError,
)
from ironforgedbot.services import wom_competition_service


class TestWomCompetitionService(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        cache = getattr(
            wom_competition_service,
            "_RECENT_COMPETITIONS_CACHE",
            {},
        )
        cache.clear()
        getattr(
            wom_competition_service,
            "_RECENT_COMPETITIONS_RATE_LIMIT_UNTIL",
            {},
        ).clear()
        self._saved_env = {}
        for key in ("WOM_API_KEY", "WOM_GROUP_ID"):
            self._saved_env[key] = os.environ.pop(key, None)
        os.environ["WOM_API_KEY"] = "test_api_key"
        os.environ["WOM_GROUP_ID"] = "12345"

    def tearDown(self):
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_recent_completed_competitions_returns_five_latest(
        self, mock_client_class
    ):
        now = datetime.now(timezone.utc)
        competitions = [
            SimpleNamespace(
                id=index,
                title=f"Competition {index}",
                ends_at=now - timedelta(days=index),
            )
            for index in range(1, 8)
        ]
        competitions.append(
            SimpleNamespace(
                id=8,
                title="Ongoing competition",
                ends_at=now + timedelta(days=1),
            )
        )
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        mock_result = Mock(is_ok=True)
        mock_result.unwrap.return_value = competitions
        mock_client.groups.get_competitions.return_value = mock_result

        async with WomCompetitionService() as service:
            result = await service.get_recent_completed_competitions()

        self.assertEqual([competition.id for competition in result], [1, 2, 3, 4, 5])
        mock_client.groups.get_competitions.assert_awaited_once_with(12345)
        mock_client.close.assert_awaited_once()

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_competition_results_sorts_and_limits_participants(
        self, mock_client_class
    ):
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        now = datetime.now(timezone.utc)
        competition = SimpleNamespace(
            id=52,
            title="Weekly spin",
            ends_at=now - timedelta(days=1),
            group_id=12345,
            participations=[],
        )
        competition.participations = [
            SimpleNamespace(
                player=SimpleNamespace(username=f"Player{index}"),
                deltas=[
                    SimpleNamespace(
                        metric="overall",
                        values=SimpleNamespace(gained=index),
                    )
                ],
                progress=SimpleNamespace(gained=index),
            )
            for index in range(12)
        ]
        mock_result = Mock(is_ok=True)
        mock_result.unwrap.return_value = competition
        mock_client.competitions.get_details.return_value = mock_result

        async with WomCompetitionService() as service:
            result_competition, winners = await service.get_competition_results(52)

        self.assertEqual(result_competition, competition)
        self.assertEqual(
            [winner.username for winner in winners],
            [f"Player{index}" for index in range(11, 1, -1)],
        )
        mock_client.competitions.get_details.assert_awaited_once_with(52)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_competition_results_rejects_unfinished_competition(
        self, mock_client_class
    ):
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        mock_result = Mock(is_ok=True)
        mock_result.unwrap.return_value = SimpleNamespace(
            id=52,
            title="Weekly spin",
            ends_at=datetime.now(timezone.utc) + timedelta(days=1),
            group_id=12345,
            participations=[],
        )
        mock_client.competitions.get_details.return_value = mock_result

        async with WomCompetitionService() as service:
            with self.assertRaises(WomCompetitionServiceError):
                await service.get_competition_results(52)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_competition_results_rejects_other_group(self, mock_client_class):
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        mock_result = Mock(is_ok=True)
        mock_result.unwrap.return_value = SimpleNamespace(
            id=52,
            title="Other group competition",
            ends_at=datetime.now(timezone.utc) - timedelta(days=1),
            group_id=99999,
            participations=[],
        )
        mock_client.competitions.get_details.return_value = mock_result

        async with WomCompetitionService() as service:
            with self.assertRaisesRegex(WomCompetitionServiceError, "configured group"):
                await service.get_competition_results(52)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_recent_completed_competitions_raises_on_api_error(
        self, mock_client_class
    ):
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        mock_result = Mock(is_ok=False)
        mock_result.unwrap_err.return_value = "WOM unavailable"
        mock_client.groups.get_competitions.return_value = mock_result

        async with WomCompetitionService() as service:
            with self.assertRaises(WomCompetitionServiceError):
                await service.get_recent_completed_competitions()

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_recent_completed_competitions_reads_large_list_once(
        self, mock_client_class
    ):
        now = datetime.now(timezone.utc)
        competitions = [
            SimpleNamespace(
                id=index,
                title=f"Competition {index}",
                ends_at=now - timedelta(days=index),
            )
            for index in range(1, 151)
        ]
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        result = Mock(is_ok=True)
        result.unwrap.return_value = competitions
        mock_client.groups.get_competitions.return_value = result

        async with WomCompetitionService() as service:
            result = await service.get_recent_completed_competitions()

        self.assertEqual(
            [competition.id for competition in result],
            [1, 2, 3, 4, 5],
        )
        mock_client.groups.get_competitions.assert_awaited_once_with(12345)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_recent_completed_competitions_uses_cache(
        self, mock_client_class
    ):
        now = datetime.now(timezone.utc)
        competitions = [
            SimpleNamespace(
                id=index,
                title=f"Competition {index}",
                ends_at=now - timedelta(days=index),
            )
            for index in range(1, 6)
        ]
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        result = Mock(is_ok=True)
        result.unwrap.return_value = competitions
        mock_client.groups.get_competitions.return_value = result

        async with WomCompetitionService() as service:
            first_result = await service.get_recent_completed_competitions()
            second_result = await service.get_recent_completed_competitions()

        self.assertEqual(first_result, second_result)
        mock_client.groups.get_competitions.assert_awaited_once_with(12345)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_recent_completed_competitions_refreshes_expired_cache(
        self, mock_client_class
    ):
        now = datetime.now(timezone.utc)
        competitions = [
            SimpleNamespace(
                id=index,
                title=f"Competition {index}",
                ends_at=now - timedelta(days=index),
            )
            for index in range(1, 6)
        ]
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        result = Mock(is_ok=True)
        result.unwrap.return_value = competitions
        mock_client.groups.get_competitions.return_value = result

        async with WomCompetitionService() as service:
            await service.get_recent_completed_competitions()
            cache_key = (12345, 5)
            cached_competitions = wom_competition_service._RECENT_COMPETITIONS_CACHE[
                cache_key
            ][1]
            wom_competition_service._RECENT_COMPETITIONS_CACHE[cache_key] = (
                0,
                cached_competitions,
            )
            await service.get_recent_completed_competitions()

        self.assertEqual(mock_client.groups.get_competitions.await_count, 2)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_concurrent_recent_competition_requests_share_fetch(
        self, mock_client_class
    ):
        now = datetime.now(timezone.utc)
        competitions = [
            SimpleNamespace(
                id=index,
                title=f"Competition {index}",
                ends_at=now - timedelta(days=index),
            )
            for index in range(1, 6)
        ]
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        result = Mock(is_ok=True)
        result.unwrap.return_value = competitions
        mock_client.groups.get_competitions.return_value = result
        first_service = WomCompetitionService()
        second_service = WomCompetitionService()

        async with first_service, second_service:
            first_result, second_result = await asyncio.gather(
                first_service.get_recent_completed_competitions(),
                second_service.get_recent_completed_competitions(),
            )

        self.assertEqual(first_result, second_result)
        mock_client.groups.get_competitions.assert_awaited_once_with(12345)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_recent_completed_competitions_reports_rate_limit(
        self, mock_client_class
    ):
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        result = Mock(is_ok=False)
        result.unwrap_err.return_value = SimpleNamespace(
            status=429,
            message="Too Many Requests",
        )
        mock_client.groups.get_competitions.return_value = result

        async with WomCompetitionService() as service:
            with self.assertRaisesRegex(WomCompetitionServiceError, "rate limit"):
                await service.get_recent_completed_competitions()
            with self.assertRaisesRegex(WomCompetitionServiceError, "rate limit"):
                await service.get_recent_completed_competitions()

        mock_client.groups.get_competitions.assert_awaited_once_with(12345)

    @patch("ironforgedbot.services.wom_competition_service.wom.Client")
    async def test_get_competition_results_observes_rate_limit_cooldown(
        self, mock_client_class
    ):
        mock_client = AsyncMock()
        mock_client_class.return_value = mock_client
        result = Mock(is_ok=False)
        result.unwrap_err.return_value = SimpleNamespace(
            status=429,
            message="Too Many Requests",
        )
        mock_client.competitions.get_details.return_value = result

        async with WomCompetitionService() as service:
            with self.assertRaisesRegex(WomCompetitionServiceError, "rate limit"):
                await service.get_competition_results(52)
            with self.assertRaisesRegex(WomCompetitionServiceError, "rate limit"):
                await service.get_competition_results(52)

        mock_client.competitions.get_details.assert_awaited_once_with(52)

    def test_init_requires_api_key(self):
        os.environ["WOM_API_KEY"] = ""

        with self.assertRaises(WomCompetitionServiceError):
            WomCompetitionService()

    def test_init_requires_valid_group_id(self):
        os.environ["WOM_GROUP_ID"] = "invalid"

        with self.assertRaises(WomCompetitionServiceError):
            WomCompetitionService()


if __name__ == "__main__":
    unittest.main()
