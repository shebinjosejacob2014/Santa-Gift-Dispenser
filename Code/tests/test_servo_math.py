from santa.servo_math import angle_to_duty_ns, sweep


def test_duty_endpoints():
    assert angle_to_duty_ns(0) == 500_000
    assert angle_to_duty_ns(180) == 2_500_000
    assert angle_to_duty_ns(90) == 1_500_000
    assert angle_to_duty_ns(-10) == 500_000 and angle_to_duty_ns(999) == 2_500_000


def test_sweep_matches_arduino():
    up = sweep(0, 180)
    assert up[:3] == [0, 2, 4] and up[-1] == 180 and len(up) == 91
    down = sweep(180, 0)
    assert down[0] == 180 and down[-1] == 0 and len(down) == 91
