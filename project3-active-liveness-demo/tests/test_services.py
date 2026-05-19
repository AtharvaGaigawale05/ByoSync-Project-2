from app.schemas import DetectedAction
from app.services import SUPPORTED_ACTIONS, generate_challenge, verify_sequence


def test_generate_challenge_has_allowed_actions():
    challenge = generate_challenge("demo_user", "pytest", sequence_length=3)

    assert challenge["challenge_id"].startswith("chl_")
    assert len(challenge["sequence"]) == 3
    assert set(challenge["sequence"]).issubset(set(SUPPORTED_ACTIONS))


def test_verify_sequence_passes_strict_order():
    expected = ["blink_twice", "smile", "turn_left"]
    detected = [
        DetectedAction(action="blink_twice", timestamp_ms=1000, confidence=0.9),
        DetectedAction(action="smile", timestamp_ms=2400, confidence=0.85),
        DetectedAction(action="turn_left", timestamp_ms=3800, confidence=0.8),
    ]

    result = verify_sequence(expected, detected)

    assert result.decision == "pass"
    assert result.score == 1.0
    assert [item.action for item in result.matched_actions] == expected


def test_verify_sequence_fails_wrong_order():
    expected = ["blink_twice", "smile", "turn_left"]
    detected = [
        DetectedAction(action="smile", timestamp_ms=1000, confidence=0.9),
        DetectedAction(action="blink_twice", timestamp_ms=2400, confidence=0.85),
        DetectedAction(action="turn_left", timestamp_ms=3800, confidence=0.8),
    ]

    result = verify_sequence(expected, detected)

    assert result.decision == "fail"
    assert result.score == 0.0
    assert "before expected" in (result.failure_reason or "")


def test_verify_sequence_flags_suspicious_speed():
    expected = ["blink_twice", "smile"]
    detected = [
        DetectedAction(action="blink_twice", timestamp_ms=1000, confidence=0.9),
        DetectedAction(action="smile", timestamp_ms=1300, confidence=0.9),
    ]

    result = verify_sequence(expected, detected)

    assert result.decision == "inconclusive"
    assert result.suspicious_speed is True
