from __future__ import annotations


def render_live_page() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Active Liveness Live Check</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: #f7f7f4;
      color: #202124;
      font: 16px/1.5 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    main { width: min(1120px, calc(100vw - 32px)); margin: 24px auto 48px; }
    header {
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 20px;
    }
    h1 {
      margin: 0;
      font-size: clamp(1.8rem, 3vw, 3rem);
      line-height: 1.08;
      letter-spacing: 0;
    }
    .grid {
      display: grid;
      grid-template-columns: minmax(300px, 420px) 1fr;
      gap: 18px;
      align-items: start;
    }
    .panel {
      background: #fff;
      border: 1px solid #d8d9d2;
      border-radius: 8px;
      padding: 18px;
    }
    .field { display: grid; gap: 6px; margin-bottom: 14px; }
    label { color: #65676b; font-size: 0.9rem; font-weight: 650; }
    input, select {
      width: 100%;
      border: 1px solid #d8d9d2;
      border-radius: 6px;
      padding: 10px 12px;
      font: inherit;
      background: #fff;
      color: #202124;
    }
    button {
      border: 0;
      border-radius: 6px;
      padding: 10px 14px;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
      background: #e7e8e1;
      color: #202124;
    }
    button.primary { background: #0b6b57; color: #fff; }
    button.primary:hover { background: #075343; }
    button:disabled { cursor: not-allowed; opacity: 0.55; }
    .button-row { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }
    .challenge { display: grid; gap: 10px; margin-top: 16px; }
    .steps { display: flex; flex-wrap: wrap; gap: 8px; }
    .step {
      border: 1px solid #d8d9d2;
      border-radius: 6px;
      padding: 8px 10px;
      background: #fbfbf8;
      font-weight: 700;
    }
    .video-shell {
      overflow: hidden;
      background: #111;
      border-radius: 8px;
      border: 1px solid #111;
      aspect-ratio: 16 / 10;
    }
    video {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
      transform: scaleX(-1);
    }
    .status { margin-top: 14px; min-height: 28px; color: #65676b; font-weight: 650; }
    .status.pass { color: #075343; }
    .status.fail { color: #a33a32; }
    .status.inconclusive { color: #8a5b00; }
    .hint { color: #65676b; margin: 8px 0 0; }
    pre {
      overflow: auto;
      max-height: 320px;
      margin: 12px 0 0;
      padding: 12px;
      border-radius: 6px;
      background: #1f2428;
      color: #eff2f3;
      font-size: 0.88rem;
    }
    @media (max-width: 820px) {
      header { align-items: start; flex-direction: column; }
      .grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>Active Liveness Live Check</h1>
        <p class="hint">Start a challenge, allow camera access, record your actions, and verify directly.</p>
      </div>
      <a href="/docs">API docs</a>
    </header>

    <section class="grid">
      <div class="panel">
        <div class="field">
          <label for="userId">User ID</label>
          <input id="userId" value="demo_user" autocomplete="off">
        </div>
        <div class="field">
          <label for="purpose">Purpose</label>
          <input id="purpose" value="learning_demo" autocomplete="off">
        </div>
        <div class="field">
          <label for="sequenceLength">Challenge length</label>
          <select id="sequenceLength">
            <option value="3" selected>3 actions</option>
            <option value="2">2 actions</option>
          </select>
        </div>
        <button class="primary" id="startChallenge">Start challenge</button>

        <div class="challenge" id="challengeBox" hidden>
          <label>Perform in order</label>
          <div class="steps" id="steps"></div>
        </div>

        <div class="button-row">
          <button id="enableCamera">Enable camera</button>
          <button class="primary" id="record" disabled>Record 8s and verify</button>
          <button id="stop" disabled>Stop and verify now</button>
        </div>
        <div class="status" id="status">Waiting for a challenge.</div>
      </div>

      <div class="panel">
        <div class="video-shell">
          <video id="preview" autoplay muted playsinline></video>
        </div>
        <pre id="result" hidden></pre>
      </div>
    </section>
  </main>

  <script>
    const userId = document.querySelector("#userId");
    const purpose = document.querySelector("#purpose");
    const sequenceLength = document.querySelector("#sequenceLength");
    const startChallenge = document.querySelector("#startChallenge");
    const enableCamera = document.querySelector("#enableCamera");
    const record = document.querySelector("#record");
    const stop = document.querySelector("#stop");
    const preview = document.querySelector("#preview");
    const steps = document.querySelector("#steps");
    const challengeBox = document.querySelector("#challengeBox");
    const statusBox = document.querySelector("#status");
    const resultBox = document.querySelector("#result");

    let challenge = null;
    let stream = null;
    let recorder = null;
    let chunks = [];
    let recordTimer = null;

    function setStatus(message, kind = "") {
      statusBox.textContent = message;
      statusBox.className = "status " + kind;
    }

    function setResult(payload) {
      resultBox.hidden = false;
      resultBox.textContent = JSON.stringify(payload, null, 2);
    }

    function prettyAction(action) {
      return action.replaceAll("_", " ");
    }

    async function startNewChallenge() {
      setStatus("Starting challenge...");
      resultBox.hidden = true;
      const response = await fetch("/start_challenge", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId.value || "demo_user",
          purpose: purpose.value || "learning_demo",
          sequence_length: Number(sequenceLength.value)
        })
      });
      if (!response.ok) throw new Error(await response.text());
      const payload = await response.json();
      challenge = payload.metadata;
      steps.innerHTML = "";
      challenge.sequence.forEach((action, index) => {
        const element = document.createElement("div");
        element.className = "step";
        element.textContent = `${index + 1}. ${prettyAction(action)}`;
        steps.appendChild(element);
      });
      challengeBox.hidden = false;
      record.disabled = !stream;
      setStatus("Challenge ready. Record yourself performing the actions.");
    }

    async function enableCameraStream() {
      setStatus("Requesting camera access...");
      stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" },
        audio: false
      });
      preview.srcObject = stream;
      record.disabled = !challenge;
      setStatus(challenge ? "Camera ready. Start recording when ready." : "Camera ready. Start a challenge next.");
    }

    function chooseMimeType() {
      const candidates = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
      return candidates.find((item) => MediaRecorder.isTypeSupported(item)) || "";
    }

    async function startRecording() {
      if (!challenge) {
        setStatus("Start a challenge first.", "fail");
        return;
      }
      if (!stream) await enableCameraStream();
      chunks = [];
      const mimeType = chooseMimeType();
      recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.push(event.data);
      };
      recorder.onstop = verifyRecording;
      recorder.start();
      record.disabled = true;
      stop.disabled = false;
      setStatus("Recording. Perform the actions now.");
      recordTimer = window.setTimeout(() => {
        if (recorder && recorder.state === "recording") recorder.stop();
      }, 8000);
    }

    async function stopRecording() {
      if (recordTimer) window.clearTimeout(recordTimer);
      if (recorder && recorder.state === "recording") recorder.stop();
    }

    async function verifyRecording() {
      stop.disabled = true;
      setStatus("Uploading and verifying recording...");
      const blob = new Blob(chunks, { type: recorder.mimeType || "video/webm" });
      const form = new FormData();
      form.append("challenge_id", challenge.challenge_id);
      form.append("user_id", userId.value || "demo_user");
      form.append("purpose", purpose.value || "learning_demo");
      form.append("video", blob, "live-challenge.webm");

      const response = await fetch("/verify_challenge", { method: "POST", body: form });
      const payload = await response.json();
      setResult(payload);
      record.disabled = false;
      if (!response.ok) {
        setStatus(payload.detail || "Verification failed.", "fail");
        return;
      }
      setStatus(`${payload.decision.toUpperCase()} - score ${Number(payload.score).toFixed(2)}`, payload.decision);
    }

    startChallenge.addEventListener("click", () => {
      startNewChallenge().catch((error) => setStatus(error.message, "fail"));
    });
    enableCamera.addEventListener("click", () => {
      enableCameraStream().catch((error) => setStatus(error.message, "fail"));
    });
    record.addEventListener("click", () => {
      startRecording().catch((error) => setStatus(error.message, "fail"));
    });
    stop.addEventListener("click", () => {
      stopRecording().catch((error) => setStatus(error.message, "fail"));
    });
  </script>
</body>
</html>
"""
