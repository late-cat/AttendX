---
title: AttendX Backend
emoji: 🎯
colorFrom: purple
colorTo: blue
sdk: docker
pinned: false
license: mit
---

# AttendX Backend - Face Recognition Attendance API

A FastAPI backend for face recognition-based attendance system powered by DeepFace and ArcFace.

## Features

- 🔍 Face recognition using ArcFace model
- 📸 Student registration with multiple photos
- ✅ Automatic attendance marking
- ☁️ Firebase Storage integration for cloud backup
- 🚀 Fast inference with embedding caching

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |
| `/system/status` | GET | System status |
| `/stats` | GET | Student statistics |
| `/recognize` | POST | Recognize one face image and optionally mark attendance |
| `/recognize/batch` | POST | Recognize 2-3 classroom images and aggregate unique students for review |
| `/register-student` | POST | Register new student |
| `/students` | GET | List all students |
| `/attendance/today` | GET | Today's attendance |
| `/attendance/logs` | GET | All attendance logs |

## Environment Variables

Set these in HF Space Settings → Variables and Secrets:

- `FIREBASE_STORAGE_BUCKET` - Your Firebase Storage bucket name
- `FIREBASE_SERVICE_ACCOUNT` - Firebase Admin service-account JSON (required in production)
- `ADMIN_EMAILS` - Addresses that are always admins, separated by commas (they must sign in with Google or a confirmed email). When it is not set, the oldest account of the Firebase project is the admin
- `REQUIRE_APPROVAL` - `false` (default, for a demo): anyone who creates an account can use the system at once, as a teacher. `true`: a new account waits until an admin approves it
- `ALLOWED_ORIGINS` - Sites allowed to call this API, separated by commas
- `APP_ENV` - Set to `local` for local development; production deployments do not use the local key fallback
- `SCHOOL_LAT`, `SCHOOL_LNG`, `ALLOWED_RADIUS_METERS` - Institution geofence configuration
- `FACE_MATCH_THRESHOLD` - ArcFace cosine-distance threshold; calibrate with labeled institutional samples
- `MIN_FACE_SIZE`, `MIN_FACE_BLUR_SCORE`, `MIN_FACE_BRIGHTNESS`, `MAX_FACE_BRIGHTNESS` - Advisory classroom face-quality thresholds
- `ENFORCE_FACE_QUALITY` - Optional strict mode; keep `false` for group/classroom photos

## Who can do what

Every request except `/` and `/system/status` must carry the caller's Firebase
sign-in as `Authorization: Bearer <ID token>`.

| | Signed-in account | Admin |
|---|---|---|
| Take attendance, see logs, register students and teachers | yes | yes |
| Delete students or teachers, clear today's attendance | no | yes |
| See accounts, change roles, switch an account off (`/accounts`) | no | yes |

`pytest tests` checks this for every route, without Firebase or the face models.

## Firebase Setup

1. Create a Firebase project
2. Generate a service account key
3. Add the service-account JSON as the `FIREBASE_SERVICE_ACCOUNT` secret in HF Space Settings

For local development only, the key may be saved as `config/serviceAccountKey.json`.

Teacher check-in/out uses a hybrid blink-to-verify liveness challenge. The
browser passively probes short webcam sequences and automatically submits after
an open/closed/open blink transition. A manual capture button is also
available; it locks a reference frame and then waits for the same blink before
submitting. The final check-in/out request repeats liveness and verifies the
teacher face and GPS together.

Blink detection uses adaptive temporal eye-region signals and, when a
compatible MediaPipe Face Mesh installation is available, eye-aspect-ratio
landmarks. The backend falls back safely to the RetinaFace eye-region signal
without making MediaPipe a mandatory deployment dependency.

## Built With

- FastAPI + Uvicorn
- DeepFace + ArcFace
- TensorFlow
- Firebase Admin SDK
