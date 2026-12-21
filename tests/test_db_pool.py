from contextlib import contextmanager
from pathlib import Path
import sys

import pytest
from fastapi import HTTPException
from psycopg_pool import PoolTimeout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

from app import main  # noqa: E402


class FakePool:
    @contextmanager
    def connection(self, timeout=None):
        yield object()

    def get_stats(self):
        return {
            "pool_size": 5,
            "pool_available": 2,
            "requests_waiting": 3,
        }


class TimeoutPool:
    def connection(self, timeout=None):
        raise PoolTimeout("test pool timeout")


def test_default_pool_is_bounded():
    assert main.DB_POOL.min_size == 2
    assert main.DB_POOL.max_size == 5


def test_get_connection_borrows_and_returns_context_connection(monkeypatch):
    monkeypatch.setattr(main, "DB_POOL", FakePool())

    with main.get_connection() as connection:
        assert connection is not None


def test_pool_timeout_increments_acquisition_error_metric(monkeypatch):
    monkeypatch.setattr(main, "DB_POOL", TimeoutPool())
    before = main.DB_POOL_ACQUIRE_ERRORS_TOTAL.labels(reason="timeout")._value.get()

    with pytest.raises(PoolTimeout):
        with main.get_connection():
            pass

    after = main.DB_POOL_ACQUIRE_ERRORS_TOTAL.labels(reason="timeout")._value.get()
    assert after == before + 1


def test_pool_gauges_are_refreshed_from_pool_stats(monkeypatch):
    monkeypatch.setattr(main, "DB_POOL", FakePool())

    main.refresh_db_pool_metrics()
    metrics_text = main.generate_latest().decode("utf-8")

    assert "db_pool_size 5.0" in metrics_text
    assert "db_pool_max_size 5.0" in metrics_text
    assert "db_pool_available_connections 2.0" in metrics_text
    assert "db_pool_in_use_connections 3.0" in metrics_text
    assert "db_pool_waiting_requests 3.0" in metrics_text


def test_lab_endpoint_is_disabled_by_default():
    if main.ENABLE_LAB_ENDPOINTS:
        pytest.skip("The local lab endpoint was explicitly enabled for this environment.")

    with pytest.raises(HTTPException) as exc:
        main.hold_db_connection_for_lab(seconds=0.2)

    assert exc.value.status_code == 404
