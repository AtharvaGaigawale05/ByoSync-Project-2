from __future__ import annotations

import math
import random
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, Iterable

from .schemas import DetectedAction, SequenceVerification
from .storage import iso_timestamp, save_challenge, utc_now


MODULE_NAME = "active_liveness"
VERSION = "0.1.0"
SUPPORTED_ACTIONS = ["blink_twice", "smile", "turn_left", "turn_right", "mouth_open"]
DEFAULT_CHALLENGE_ACTIONS = ["blink_twice", "smile", "turn_left", "turn_right"]


@dataclass(frozen=True)
class DetectorThresholds:
    blink_ear: float = 0.2
    smile_ratio: float = 0.42
    mouth_open_ratio: float = 0.055
    turn_ratio: float = 0.07
    min_action_gap_ms: int = 700


THRESHOLDS = DetectorThresholds()


def generate_challenge(
    user_id: str,
    purpose: str,
    sequence_length: int = 3,
    expires_in_seconds: int = 180,
) -> dict[str, Any]:
    """Create a local challenge entry with a random action sequence."""
    sequence_length = max(2, min(3, sequence_length))
    sequence = random.sample(DEFAULT_CHALLENGE_ACTIONS, sequence_length)
    now = utc_now()
    challenge = {
        "challenge_id": f"chl_{uuid.uuid4().hex[:12]}",
        "user_id": user_id,
        "purpose": purpose,
        "sequence": sequence,
        "status": "started",
        "created_at": iso_timestamp(now),
        "expires_at": iso_timestamp(now + timedelta(seconds=expires_in_seconds)),
    }
    save_challenge(challenge)
    return challenge


def verify_sequence(
    expected_sequence: list[str],
    detected_actions: Iterable[DetectedAction | dict[str, Any]],
    thresholds: DetectorThresholds = THRESHOLDS,
) -> SequenceVerification:
    """Verify that detected actions match the challenge in strict order."""
    normalized = [_as_detected_action(item) for item in detected_actions]
    normalized.sort(key=lambda item: item.timestamp_ms)

    expected_index = 0
    matched: list[DetectedAction] = []
    failure_reason: str | None = None

    for event in normalized:
        if expected_index >= len(expected_sequence):
            break

        expected = expected_sequence[expected_index]
        if event.action == expected:
            matched.append(event)
            expected_index += 1
            continue

        if event.action in expected_sequence[expected_index + 1 :]:
            failure_reason = (
                f"Detected {event.action} before expected action {expected}."
            )
            break

    score = len(matched) / len(expected_sequence) if expected_sequence else 0.0
    suspicious_speed = _has_suspicious_speed(matched, thresholds.min_action_gap_ms)

    if score == 1.0:
        decision = "pass"
        confidence = min(1.0, _mean_confidence(matched))
        if suspicious_speed:
            decision = "inconclusive"
            failure_reason = "Challenge was completed suspiciously fast."
    else:
        decision = "fail"
        confidence = max(0.2, score)
        if failure_reason is None:
            missing = expected_sequence[expected_index:]
            failure_reason = f"Missing expected action(s): {', '.join(missing)}."

    return SequenceVerification(
        score=round(score, 4),
        decision=decision,
        confidence=round(confidence, 4),
        matched_actions=matched,
        failure_reason=failure_reason,
        suspicious_speed=suspicious_speed,
    )


def detect_actions_from_video(
    video_path: Path,
    thresholds: DetectorThresholds = THRESHOLDS,
    sample_every_n_frames: int = 3,
) -> list[DetectedAction]:
    """Detect simple facial actions from a short video using MediaPipe Face Mesh."""
    try:
        import cv2
        import mediapipe as mp
    except ImportError as exc:
        raise RuntimeError(
            "OpenCV and MediaPipe are required for video verification. "
            "Install requirements.txt first."
        ) from exc

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError(f"Could not open uploaded video: {video_path}")

    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    face_mesh = mp.solutions.face_mesh.FaceMesh(
        static_image_mode=False,
        max_num_faces=1,
        refine_landmarks=True,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    events: list[DetectedAction] = []
    blink_tracker = BlinkTwiceTracker()
    stable_tracker = StableActionTracker()
    frame_index = 0

    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame_index % sample_every_n_frames != 0:
                frame_index += 1
                continue

            timestamp_ms = int((frame_index / fps) * 1000)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = face_mesh.process(rgb_frame)
            if not result.multi_face_landmarks:
                frame_index += 1
                continue

            landmarks = result.multi_face_landmarks[0].landmark
            features = extract_landmark_features(landmarks)

            blink_event = blink_tracker.update(
                is_closed=features["eye_aspect_ratio"] < thresholds.blink_ear,
                timestamp_ms=timestamp_ms,
                confidence=_confidence_below(
                    features["eye_aspect_ratio"], thresholds.blink_ear
                ),
                evidence=features,
            )
            if blink_event:
                events.append(blink_event)

            candidates = {
                "smile": features["smile_ratio"] > thresholds.smile_ratio,
                "mouth_open": features["mouth_open_ratio"] > thresholds.mouth_open_ratio,
                "turn_left": features["head_turn_ratio"] < -thresholds.turn_ratio,
                "turn_right": features["head_turn_ratio"] > thresholds.turn_ratio,
            }
            confidences = {
                "smile": _confidence_above(
                    features["smile_ratio"], thresholds.smile_ratio
                ),
                "mouth_open": _confidence_above(
                    features["mouth_open_ratio"], thresholds.mouth_open_ratio
                ),
                "turn_left": _confidence_above(
                    abs(features["head_turn_ratio"]), thresholds.turn_ratio
                ),
                "turn_right": _confidence_above(
                    abs(features["head_turn_ratio"]), thresholds.turn_ratio
                ),
            }
            events.extend(
                stable_tracker.update(
                    candidates=candidates,
                    confidences=confidences,
                    evidence=features,
                    timestamp_ms=timestamp_ms,
                )
            )
            frame_index += 1
    finally:
        capture.release()
        face_mesh.close()

    return events


def extract_landmark_features(landmarks: Any) -> dict[str, float]:
    """Convert MediaPipe landmarks into small geometry features."""
    left_eye = _eye_aspect_ratio(landmarks, 33, 160, 158, 133, 153, 144)
    right_eye = _eye_aspect_ratio(landmarks, 362, 385, 387, 263, 373, 380)
    eye_aspect_ratio = (left_eye + right_eye) / 2

    face_width = max(_distance(landmarks[234], landmarks[454]), 0.001)
    mouth_width = _distance(landmarks[61], landmarks[291])
    mouth_open = _distance(landmarks[13], landmarks[14])
    nose_x = landmarks[1].x
    face_center_x = (landmarks[234].x + landmarks[454].x) / 2

    return {
        "eye_aspect_ratio": round(eye_aspect_ratio, 4),
        "smile_ratio": round(mouth_width / face_width, 4),
        "mouth_open_ratio": round(mouth_open / face_width, 4),
        "head_turn_ratio": round((nose_x - face_center_x) / face_width, 4),
    }


class BlinkTwiceTracker:
    def __init__(self, max_gap_ms: int = 3500, cooldown_ms: int = 1500) -> None:
        self.max_gap_ms = max_gap_ms
        self.cooldown_ms = cooldown_ms
        self.was_closed = False
        self.blink_times: list[int] = []
        self.last_event_ms = -cooldown_ms

    def update(
        self,
        *,
        is_closed: bool,
        timestamp_ms: int,
        confidence: float,
        evidence: dict[str, float],
    ) -> DetectedAction | None:
        event: DetectedAction | None = None
        if self.was_closed and not is_closed:
            self.blink_times.append(timestamp_ms)
            self.blink_times = [
                item for item in self.blink_times if timestamp_ms - item <= self.max_gap_ms
            ]
            if (
                len(self.blink_times) >= 2
                and timestamp_ms - self.last_event_ms >= self.cooldown_ms
            ):
                self.last_event_ms = timestamp_ms
                self.blink_times.clear()
                event = DetectedAction(
                    action="blink_twice",
                    timestamp_ms=timestamp_ms,
                    confidence=max(0.5, confidence),
                    evidence=evidence,
                )
        self.was_closed = is_closed
        return event


class StableActionTracker:
    def __init__(self, min_frames: int = 2, cooldown_ms: int = 1200) -> None:
        self.min_frames = min_frames
        self.cooldown_ms = cooldown_ms
        self.counts: dict[str, int] = {}
        self.last_event_ms: dict[str, int] = {}

    def update(
        self,
        *,
        candidates: dict[str, bool],
        confidences: dict[str, float],
        evidence: dict[str, float],
        timestamp_ms: int,
    ) -> list[DetectedAction]:
        events: list[DetectedAction] = []
        for action, is_present in candidates.items():
            self.counts[action] = self.counts.get(action, 0) + 1 if is_present else 0
            last_ms = self.last_event_ms.get(action, -self.cooldown_ms)
            if (
                self.counts[action] >= self.min_frames
                and timestamp_ms - last_ms >= self.cooldown_ms
            ):
                self.last_event_ms[action] = timestamp_ms
                events.append(
                    DetectedAction(
                        action=action,
                        timestamp_ms=timestamp_ms,
                        confidence=confidences[action],
                        evidence=evidence,
                    )
                )
        return events


def measure_latency_ms(start_time: float) -> int:
    return int((time.perf_counter() - start_time) * 1000)


def _as_detected_action(item: DetectedAction | dict[str, Any]) -> DetectedAction:
    if isinstance(item, DetectedAction):
        return item
    return DetectedAction(**item)


def _has_suspicious_speed(events: list[DetectedAction], min_gap_ms: int) -> bool:
    if len(events) < 2:
        return False
    gaps = [
        later.timestamp_ms - earlier.timestamp_ms
        for earlier, later in zip(events, events[1:])
    ]
    return any(gap < min_gap_ms for gap in gaps)


def _mean_confidence(events: list[DetectedAction]) -> float:
    if not events:
        return 0.0
    return sum(event.confidence for event in events) / len(events)


def _eye_aspect_ratio(
    landmarks: Any,
    outer: int,
    upper_outer: int,
    upper_inner: int,
    inner: int,
    lower_inner: int,
    lower_outer: int,
) -> float:
    vertical_one = _distance(landmarks[upper_outer], landmarks[lower_outer])
    vertical_two = _distance(landmarks[upper_inner], landmarks[lower_inner])
    horizontal = max(_distance(landmarks[outer], landmarks[inner]), 0.001)
    return (vertical_one + vertical_two) / (2 * horizontal)


def _distance(point_a: Any, point_b: Any) -> float:
    return math.sqrt(
        (point_a.x - point_b.x) ** 2
        + (point_a.y - point_b.y) ** 2
        + (getattr(point_a, "z", 0.0) - getattr(point_b, "z", 0.0)) ** 2
    )


def _confidence_above(value: float, threshold: float) -> float:
    if threshold <= 0:
        return 0.5
    return max(0.5, min(1.0, 0.5 + ((value - threshold) / threshold)))


def _confidence_below(value: float, threshold: float) -> float:
    if threshold <= 0:
        return 0.5
    return max(0.5, min(1.0, 0.5 + ((threshold - value) / threshold)))
