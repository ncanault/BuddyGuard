from buddyguard.ledbar import GREEN, OFF, ORANGE, RED, LedBar, MockStrip, encode, frame


def snap(percent, charging=False):
    return {
        "percent": percent,
        "charging": charging,
        "low": not charging and percent < 20,
        "critical": not charging and percent < 10,
    }


def test_no_reading_is_dark():
    assert frame(None, 0.0) == [OFF] * 8


def test_steady_green_bar_follows_level():
    assert frame(snap(100), 0.0) == [GREEN] * 8
    assert frame(snap(50), 0.0) == [GREEN] * 4 + [OFF] * 4
    assert frame(snap(51), 3.7) == [GREEN] * 5 + [OFF] * 3


def test_low_is_orange():
    assert frame(snap(15), 0.0) == [ORANGE] * 2 + [OFF] * 6


def test_critical_blinks_red_and_never_empty():
    assert frame(snap(5), 0.1) == [RED] + [OFF] * 7
    assert frame(snap(5), 0.6) == [OFF] * 8
    assert frame(snap(0), 0.1) == [RED] + [OFF] * 7


def test_charging_fills_from_level_then_restarts():
    seen = [frame(snap(50, charging=True), step * 0.3 + 0.01).count(GREEN) for step in range(6)]
    assert seen == [4, 5, 6, 7, 8, 4]


def test_charged_is_all_green():
    assert frame(snap(100, charging=True), 1.23) == [GREEN] * 8


def test_encode_bits_and_order():
    data = encode([(0, 255, 0)])  # vert : premier octet envoyé à 1 partout
    assert data[0] == 0
    assert data[1:4] == bytes([0b11011011, 0b01101101, 0b10110110])
    assert data[4:7] == bytes([0b10010010, 0b01001001, 0b00100100])
    assert len(data) == 1 + 9 + 100


def test_bar_writes_only_on_change_and_clears_on_close():
    strip = MockStrip()
    bar = LedBar(strip, count=8, brightness=0.5)
    bar.update(snap(50), 0.0)
    bar.update(snap(50), 5.0)
    assert strip.writes == 1
    assert strip.colors[:4] == [(0, 128, 0)] * 4
    bar.close()
    assert strip.colors == [OFF] * 8
