# Project 3: Active Liveness Challenge-Response Demo

This is the Bleep Education x ByoSync internship Project 3 submission. It builds a local challenge-response liveness demo where a user receives a random sequence of actions, records a short video, and the app checks whether the actions were performed in order.

## What It Builds

- `POST /start_challenge` creates a random 2-3 step challenge.
- `POST /verify_challenge` accepts a recorded video and verifies the action order.
- Supported actions: `blink_twice`, `smile`, `turn_left`, `turn_right`, and optional `mouth_open`.
- Streamlit demo for starting a challenge, uploading/recording video, and viewing pass/fail results.
- Local activity log in `data/activity_log.jsonl`.
- No database, Docker, cloud deployment, production login, or zero-biometric-storage claim.

## Folder Structure

```text
app/
  main.py
  schemas.py
  services.py
  storage.py
demo/
  streamlit_app.py
data/
  .gitkeep
tests/
  test_api.py
  test_services.py
requirements.txt
report.md
```

## Setup

Use Python 3.10 or 3.11.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run The API

```bash
uvicorn app.main:app --reload
```

Open the API docs at:

```text
http://127.0.0.1:8000/docs
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

Start challenge:

```bash
curl -X POST http://127.0.0.1:8000/start_challenge ^
  -H "Content-Type: application/json" ^
  -d "{\"user_id\":\"demo_user\",\"purpose\":\"learning_demo\",\"sequence_length\":3}"
```

Verify challenge:

```bash
curl -X POST http://127.0.0.1:8000/verify_challenge ^
  -F "challenge_id=chl_example" ^
  -F "user_id=demo_user" ^
  -F "purpose=learning_demo" ^
  -F "video=@data/sample_challenge.mp4"
```

## Run The Demo UI

Start the API first, then run:

```bash
streamlit run demo/streamlit_app.py
```

In the Streamlit app, click `Start challenge`, then use `Record live from this
laptop and verify` for the main live demo. You can also upload a saved video if
you want to test the same challenge with an existing recording.


## After Restarting The Laptop

The demo servers stop when the laptop restarts. To start everything again, double-click:

```text
START_DEMO.bat
```

Then open:

```text
http://localhost:8501
```

To stop both local servers, double-click:

```text
STOP_DEMO.bat
```
## Run Tests

```bash
pytest
```

The tests cover challenge generation, strict sequence matching, suspicious-speed detection, and basic API response shape.

## How Detection Works

The backend uses MediaPipe Face Mesh landmarks and simple geometry thresholds:

- Blink: eye aspect ratio drops below `0.20`; two closed-open cycles become `blink_twice`.
- Smile: mouth width divided by face width goes above `0.42`.
- Mouth open: lip distance divided by face width goes above `0.055`.
- Head turn: nose offset from face center goes below `-0.07` for left or above `0.07` for right.
- Sequence verification: a strict state machine matches detected actions against the challenge order.

These thresholds are intentionally simple so interns can explain and tune them.

## Team Split For 6 Members

1. API and schemas: FastAPI endpoints, request/response validation.
2. MediaPipe pipeline: frame extraction and landmark feature calculation.
3. Action detectors: blink, smile, head-turn, and threshold tuning.
4. Streamlit demo: challenge flow, video upload/recording, result display.
5. Testing: unit tests, API tests, edge cases, wrong-order videos.
6. Report and demo prep: findings, limitations, screenshots, final walkthrough.

## Privacy And Storage Rules

- Do not push real personal videos or face media to GitHub.
- Keep videos and logs inside `data/`, which is ignored by Git.
- Activity logs store only challenge metadata, scores, and decisions.
- The demo does not claim production-grade security or ByoSync proprietary biometric storage.
