from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class SRSResult:
    repetitions: int
    interval_days: int
    ease_factor: Decimal
    due_at: datetime
    lapses: int


def calculate_sm2(
    quality: int,
    repetitions: int,
    interval_days: int,
    ease_factor: Decimal | float,
    lapses: int = 0,
    now: datetime | None = None,
) -> SRSResult:
    """SM-2 scheduling core. quality is an integer from 0 to 5."""
    if not 0 <= quality <= 5:
        raise ValueError("quality must be between 0 and 5")
    if repetitions < 0 or interval_days < 0:
        raise ValueError("repetitions and interval_days cannot be negative")

    old_ef = Decimal(str(ease_factor))
    delta = Decimal("0.1") - Decimal(5 - quality) * (
        Decimal("0.08") + Decimal(5 - quality) * Decimal("0.02")
    )
    new_ef = max(Decimal("1.30"), old_ef + delta).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    if quality < 3:
        new_repetitions = 0
        new_interval = 1
        new_lapses = lapses + 1
    else:
        new_repetitions = repetitions + 1
        new_lapses = lapses
        if new_repetitions == 1:
            new_interval = 1
        elif new_repetitions == 2:
            new_interval = 6
        else:
            new_interval = max(1, int((Decimal(interval_days) * new_ef).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )))

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)

    return SRSResult(
        repetitions=new_repetitions,
        interval_days=new_interval,
        ease_factor=new_ef,
        due_at=current + timedelta(days=new_interval),
        lapses=new_lapses,
    )
