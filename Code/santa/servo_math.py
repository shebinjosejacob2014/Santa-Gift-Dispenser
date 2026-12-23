"""Servo angle math shared by the PWM driver."""


def angle_to_duty_ns(angle: float, min_us: int = 500, max_us: int = 2500) -> int:
    """Convert 0-180 degrees to a PWM high time in nanoseconds (clamped)."""
    a = min(max(float(angle), 0.0), 180.0)
    return int(round((min_us + (max_us - min_us) * a / 180.0) * 1000))


def sweep(start: int, end: int, step: int = 2) -> list:
    """Angles visited by the Arduino for-loop from start to end inclusive."""
    if start <= end:
        return list(range(start, end + 1, step))
    return list(range(start, end - 1, -step))
