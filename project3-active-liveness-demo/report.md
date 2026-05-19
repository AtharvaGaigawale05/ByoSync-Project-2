# 1-Page Report: Active Liveness Challenge-Response Demo

## Summary

This project implements an active liveness demo for the ByoSync internship brief. The system starts a random challenge of 2-3 actions, asks the user to record a short face video, detects facial actions with MediaPipe Face Mesh landmarks, and verifies whether the actions happened in the correct order.

## Model And Logic

The demo uses a geometry-based approach instead of a heavy trained model. MediaPipe Face Mesh provides facial landmarks. The service converts landmarks into four simple features: eye aspect ratio, smile ratio, mouth-open ratio, and head-turn ratio. A state machine then converts frame-level signals into actions and checks them against the challenge sequence.

Current thresholds:

- Blink: eye aspect ratio below `0.20`; two blinks within `3.5s` produce `blink_twice`.
- Smile: mouth width divided by face width above `0.42`.
- Mouth open: lip distance divided by face width above `0.055`.
- Head turn: nose offset from face center below `-0.07` for left or above `0.07` for right.
- Suspicious speed: matched challenge actions less than `700ms` apart are marked inconclusive.

## Results To Demonstrate

The team should record at least three short videos:

- Correct order: expected to return `pass`.
- Wrong order: expected to return `fail`.
- Missing action or unclear lighting: expected to return `fail` or `inconclusive`.

The API writes activity records to `data/activity_log.jsonl` for both challenge start and verification.

## Limitations

This is a learning demo, not a production liveness system. Thresholds depend on camera quality, lighting, face distance, glasses, facial hair, and whether the webcam preview is mirrored. The head-turn direction may need tuning for a specific camera setup. The system does not detect every replay attack, deepfake, or spoofing attempt. It also does not implement any ByoSync proprietary zero-biometric-storage protocol.

## Next Improvements

The next version should add a small evaluation table with at least 20 attempts, tune thresholds per device, add low-light tests, and compare MediaPipe landmark logic with a pretrained liveness model. A future stretch goal is a speak-random-number challenge that combines this project with voice verification.
