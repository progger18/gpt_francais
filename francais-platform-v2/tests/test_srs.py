from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.srs import calculate_sm2


def test_first_successful_review_is_one_day():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = calculate_sm2(quality=4, repetitions=0, interval_days=0, ease_factor=Decimal("2.50"), now=now)
    assert result.repetitions == 1
    assert result.interval_days == 1
    assert result.due_at.day == 2


def test_second_successful_review_is_six_days():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = calculate_sm2(quality=4, repetitions=1, interval_days=1, ease_factor=Decimal("2.50"), now=now)
    assert result.repetitions == 2
    assert result.interval_days == 6


def test_failed_review_resets_repetitions_and_counts_lapse():
    result = calculate_sm2(quality=2, repetitions=4, interval_days=30, ease_factor=2.5, lapses=1)
    assert result.repetitions == 0
    assert result.interval_days == 1
    assert result.lapses == 2


def test_ease_factor_never_below_minimum():
    result = calculate_sm2(quality=0, repetitions=1, interval_days=6, ease_factor=1.3)
    assert result.ease_factor == Decimal("1.30")


def test_invalid_quality_is_rejected():
    with pytest.raises(ValueError):
        calculate_sm2(quality=6, repetitions=0, interval_days=0, ease_factor=2.5)
