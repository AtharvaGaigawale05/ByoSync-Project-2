from __future__ import annotations

import tempfile
import time
from pathlib import Path

import requests
import streamlit as st


API_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Active Liveness Demo",
    page_icon="",
    layout="centered",
)

st.title("Active Liveness Challenge")

api_url = st.sidebar.text_input("API URL", value=API_URL)
user_id = st.sidebar.text_input("User ID", value="demo_user")
purpose = st.sidebar.text_input("Purpose", value="learning_demo")
sequence_length = st.sidebar.segmented_control("Actions", options=[2, 3], default=3)

if "challenge" not in st.session_state:
    st.session_state.challenge = None


def show_result(result: dict) -> None:
    decision = result["decision"]
    if decision == "pass":
        st.success(f"PASS - score {result['score']:.2f}")
    elif decision == "fail":
        st.error(f"FAIL - score {result['score']:.2f}")
    else:
        st.warning(f"INCONCLUSIVE - score {result['score']:.2f}")

    st.progress(float(result["score"]))
    st.caption(f"Latency: {result['latency_ms']} ms")

    detected = result["metadata"].get("detected_actions", [])
    if detected:
        st.dataframe(detected, use_container_width=True)
    reason = result["metadata"].get("failure_reason")
    if reason:
        st.info(reason)


def verify_video_file(path: Path, filename: str, content_type: str) -> dict:
    with path.open("rb") as handle:
        response = requests.post(
            f"{api_url}/verify_challenge",
            data={
                "challenge_id": st.session_state.challenge["challenge_id"],
                "user_id": user_id,
                "purpose": purpose,
            },
            files={"video": (filename, handle, content_type)},
            timeout=120,
        )
    response.raise_for_status()
    return response.json()


def record_local_webcam(output_path: Path, duration_seconds: int = 8) -> None:
    import cv2

    capture = cv2.VideoCapture(0)
    if not capture.isOpened():
        raise RuntimeError(
            "Could not open the local webcam. Check Windows camera privacy settings."
        )

    fps = 20
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 480)
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"MJPG"),
        fps,
        (width, height),
    )
    preview = st.empty()
    started_at = time.perf_counter()
    try:
        while time.perf_counter() - started_at < duration_seconds:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("Could not read a frame from the webcam.")
            writer.write(frame)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            remaining = max(0, duration_seconds - int(time.perf_counter() - started_at))
            preview.image(
                rgb_frame,
                channels="RGB",
                caption=f"Recording live webcam... {remaining}s left",
            )
    finally:
        writer.release()
        capture.release()


if st.button("Start challenge", type="primary"):
    try:
        response = requests.post(
            f"{api_url}/start_challenge",
            json={
                "user_id": user_id,
                "purpose": purpose,
                "sequence_length": sequence_length,
            },
            timeout=10,
        )
        response.raise_for_status()
        st.session_state.challenge = response.json()["metadata"]
    except requests.RequestException as exc:
        st.error(f"Could not start challenge: {exc}")

challenge = st.session_state.challenge
if challenge:
    st.subheader("Perform these actions in order")
    columns = st.columns(len(challenge["sequence"]))
    for index, action in enumerate(challenge["sequence"], start=1):
        columns[index - 1].metric(f"Step {index}", action.replace("_", " "))

    if st.button("Record live from this laptop and verify"):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".avi") as tmp_file:
            tmp_path = Path(tmp_file.name)
        try:
            with st.spinner("Recording for 8 seconds. Perform the challenge actions now."):
                record_local_webcam(tmp_path)
            with st.spinner("Verifying live recording..."):
                result = verify_video_file(tmp_path, "live-challenge.avi", "video/x-msvideo")
            show_result(result)
        except (RuntimeError, requests.RequestException) as exc:
            st.error(f"Could not verify live recording: {exc}")
        finally:
            tmp_path.unlink(missing_ok=True)

    uploaded_video = st.file_uploader(
        "Upload a short challenge video",
        type=["mp4", "mov", "avi", "mkv", "webm"],
    )

    if uploaded_video and st.button("Verify uploaded video"):
        suffix = Path(uploaded_video.name).suffix or ".mp4"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
            tmp_file.write(uploaded_video.getbuffer())
            tmp_path = Path(tmp_file.name)
        try:
            result = verify_video_file(tmp_path, uploaded_video.name, "video/mp4")
            show_result(result)
        except requests.RequestException as exc:
            st.error(f"Could not verify challenge: {exc}")
        finally:
            tmp_path.unlink(missing_ok=True)
else:
    st.info("Start a challenge, then record live from this laptop or upload a video.")
