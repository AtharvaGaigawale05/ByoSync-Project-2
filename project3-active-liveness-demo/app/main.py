from __future__ import annotations

import time
from datetime import UTC, datetime

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from . import services, storage
from .live_page import render_live_page
from .schemas import (
    HealthResponse,
    StandardResponse,
    StartChallengeRequest,
    VersionResponse,
)


app = FastAPI(
    title="Project 3: Active Liveness Challenge-Response Demo",
    version=services.VERSION,
    description="Internship demo for blink/smile/head-turn challenge verification.",
)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        module=services.MODULE_NAME,
        version=services.VERSION,
    )


@app.get("/version", response_model=VersionResponse)
def version() -> VersionResponse:
    return VersionResponse(
        module=services.MODULE_NAME,
        version=services.VERSION,
        api="FastAPI",
        model_names=["MediaPipe Face Mesh", "geometry-threshold-state-machine"],
        supported_actions=services.SUPPORTED_ACTIONS,
    )


@app.get("/live", response_class=HTMLResponse)
def live() -> HTMLResponse:
    return HTMLResponse(render_live_page())


@app.post("/start_challenge", response_model=StandardResponse)
def start_challenge(request: StartChallengeRequest) -> StandardResponse:
    start_time = time.perf_counter()
    challenge = services.generate_challenge(
        user_id=request.user_id,
        purpose=request.purpose,
        sequence_length=request.sequence_length,
    )
    metadata = {
        "challenge_id": challenge["challenge_id"],
        "sequence": challenge["sequence"],
        "expires_at": challenge["expires_at"],
    }
    event = storage.create_activity_event(
        user_id=request.user_id,
        action="start_challenge",
        purpose=request.purpose,
        result="pass",
        score=1.0,
        metadata=metadata,
    )
    storage.append_activity_event(event)
    return StandardResponse(
        module=services.MODULE_NAME,
        score=1.0,
        decision="pass",
        confidence=1.0,
        metadata=metadata,
        activity_event=event,
        latency_ms=services.measure_latency_ms(start_time),
    )


@app.post("/verify_challenge", response_model=StandardResponse)
async def verify_challenge(
    challenge_id: str = Form(...),
    user_id: str = Form("demo_user"),
    purpose: str = Form("learning_demo"),
    video: UploadFile = File(...),
) -> StandardResponse:
    start_time = time.perf_counter()
    challenge = storage.get_challenge(challenge_id)
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge was not found.")
    if challenge["user_id"] != user_id:
        raise HTTPException(status_code=400, detail="Challenge user_id does not match.")
    if _is_expired(challenge["expires_at"]):
        storage.update_challenge(challenge_id, status="expired")
        raise HTTPException(status_code=400, detail="Challenge has expired.")

    upload_path = storage.safe_upload_path(video.filename or "challenge.mp4")
    with upload_path.open("wb") as handle:
        handle.write(await video.read())

    try:
        detected_actions = services.detect_actions_from_video(upload_path)
        verification = services.verify_sequence(challenge["sequence"], detected_actions)
    except Exception as exc:
        verification = services.SequenceVerification(
            score=0.0,
            decision="inconclusive",
            confidence=0.0,
            matched_actions=[],
            failure_reason=str(exc),
            suspicious_speed=False,
        )

    metadata = {
        "challenge_id": challenge_id,
        "expected_sequence": challenge["sequence"],
        "detected_actions": [
            action.model_dump() for action in detected_actions
        ]
        if "detected_actions" in locals()
        else [],
        "matched_actions": [
            action.model_dump() for action in verification.matched_actions
        ],
        "failure_reason": verification.failure_reason,
        "suspicious_speed": verification.suspicious_speed,
        "video_filename": video.filename,
    }
    storage.update_challenge(challenge_id, status=verification.decision)
    event = storage.create_activity_event(
        user_id=user_id,
        action="verify_challenge",
        purpose=purpose,
        result=verification.decision,
        score=verification.score,
        metadata={
            "challenge_id": challenge_id,
            "expected_sequence": challenge["sequence"],
            "detected_action_count": len(metadata["detected_actions"]),
            "failure_reason": verification.failure_reason,
        },
    )
    storage.append_activity_event(event)
    return StandardResponse(
        module=services.MODULE_NAME,
        score=verification.score,
        decision=verification.decision,
        confidence=verification.confidence,
        metadata=metadata,
        activity_event=event,
        latency_ms=services.measure_latency_ms(start_time),
    )


def _is_expired(expires_at: str) -> bool:
    parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    return parsed < datetime.now(UTC)
