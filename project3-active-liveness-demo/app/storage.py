from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .schemas import ActivityEvent, Decision


MODULE_NAME = "active_liveness"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
CHALLENGE_FILE = DATA_DIR / "challenges.json"
ACTIVITY_LOG_FILE = DATA_DIR / "activity_log.jsonl"


def utc_now() -> datetime:
    return datetime.now(UTC)


def iso_timestamp(moment: datetime | None = None) -> str:
    return (moment or utc_now()).isoformat().replace("+00:00", "Z")


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def read_json(path: Path, default: Any) -> Any:
    ensure_data_dirs()
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    ensure_data_dirs()
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    tmp_path.replace(path)


def load_challenges() -> dict[str, Any]:
    return read_json(CHALLENGE_FILE, {})


def save_challenges(challenges: dict[str, Any]) -> None:
    write_json(CHALLENGE_FILE, challenges)


def save_challenge(challenge: dict[str, Any]) -> None:
    challenges = load_challenges()
    challenges[challenge["challenge_id"]] = challenge
    save_challenges(challenges)


def get_challenge(challenge_id: str) -> dict[str, Any] | None:
    return load_challenges().get(challenge_id)


def update_challenge(challenge_id: str, **updates: Any) -> None:
    challenges = load_challenges()
    if challenge_id not in challenges:
        return
    challenges[challenge_id].update(updates)
    save_challenges(challenges)


def create_activity_event(
    *,
    user_id: str,
    action: str,
    purpose: str,
    result: Decision,
    score: float,
    metadata: dict[str, Any] | None = None,
) -> ActivityEvent:
    return ActivityEvent(
        event_id=f"evt_{uuid.uuid4().hex[:12]}",
        user_id=user_id,
        module=MODULE_NAME,
        action=action,
        purpose=purpose,
        result=result,
        score=round(float(score), 4),
        timestamp=iso_timestamp(),
        metadata=metadata or {},
    )


def append_activity_event(event: ActivityEvent) -> None:
    ensure_data_dirs()
    with ACTIVITY_LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(event.model_dump_json() + "\n")


def safe_upload_path(filename: str) -> Path:
    ensure_data_dirs()
    suffix = Path(filename).suffix.lower() or ".mp4"
    return UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
