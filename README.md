# Andaaz Se — AI Cooking Demonstration to Personalized Recipe Generator

**Andaaz Se** converts cooking demonstration videos (MP4 uploads or YouTube links) into structured, beginner-friendly, and personalized recipes by fusing **what the cook says** (multilingual speech recognition), **what the cook physically does** (FFmpeg + OpenCV + multimodal vision), and **agentic synthesis & adaptation** (Strands Agents).

Every uploaded or imported video is processed dynamically—never from hardcoded or static recipe templates.

---

## Key Features

- **YouTube Link Import & MP4 Upload**: Paste any YouTube video or Shorts URL (`yt-dlp`) or drag-and-drop an MP4 file, with instant video preview and clickable timestamp seeking.
- **Multilingual Speech Recognition (English, Hindi & Tamil)**: Supports automatic language detection or explicit selection (`en`, `hi`, `ta`) across **Amazon Transcribe** (`en-US`, `en-IN`, `hi-IN`, `ta-IN`) and local `faster-whisper`.
- **Multimodal Visual Cooking Analysis**: Samples representative frames via OpenCV and identifies physical cooking actions, visible ingredients, and visual cues (browning, sizzling, texture, consistency).
- **"Cook It Your Way" Recipe Personalization**:
  - Customize **servings** (`1–20`), **spice level** (`Very Mild` to `Extra Spicy`), **oil**, **salt**, **taste** (`Balanced`, `Tangy`, `Sweet`, `Savory`), **dietary preference** (`No Restriction`, `Vegetarian`, `Vegan`, `Egg-free`), and custom instructions.
  - **Personal Cooking Profile**: Save default preferences in SQLite and override them per recipe without overwriting your saved profile.
  - **Original vs. Personalized View**: Switch between the original video recipe and your adapted version with **What Changed** highlights.
  - **Post-Adaptation Validation**: Verifies ingredient consistency, dietary compliance, unscaled cooking temperatures/durations, and food safety.
- **Kitchen-Friendly Digital Cookbook & PDF Export**: Warm culinary light theme, responsive mobile layout, **Keep Screen Awake** toggle, **Mark Done** step tracking, interactive ingredient checklist, and one-click **Download PDF** export.

---

## How AWS Powers Andaaz Se

Andaaz Se is architected around AWS managed AI and storage services, with seamless Gemini and local Ollama fallbacks for offline or constrained environments:

1. **Amazon S3 (`S3StorageService`)**:
   - Stores uploaded MP4 cooking videos (`{S3_PREFIX}/{video_id}/{filename}`) and FFmpeg-extracted 16kHz mono WAV audio tracks (`{S3_PREFIX}/{video_id}/audio.wav`).
   - Acts as the durable media source for Amazon Transcribe jobs and preserves uploaded video assets in the cloud even when running Gemini or local inference.
2. **Amazon Transcribe (`TranscribeService`)**:
   - Runs asynchronous transcription jobs directly against audio stored in Amazon S3.
   - Supports multi-language identification and targeted recognition across **English (`en-US`, `en-IN`)**, **Hindi (`hi-IN`)**, and **Tamil (`ta-IN`)**, returning precise start/end timestamps used for interactive video seeking.
3. **Amazon Bedrock (`VisionService`, `RecipeAgentService`, `RecipeAdaptationService`)**:
   - **Multimodal Frame Vision**: Sends sampled JPEG frames to a Bedrock vision model (`BEDROCK_VISION_MODEL_ID`) to extract physical cooking actions, visible ingredients, and visual doneness cues.
   - **Strands Agents Synthesis & Adaptation**: Uses `BedrockModel` (`BEDROCK_AGENT_MODEL_ID`) inside the **Strands Agents SDK** with custom `@tool` functions (`get_observed_ingredients`, `get_cooking_actions`, `get_timestamped_transcript`) to synthesize the original `RecipeSchema` JSON without inventing missing quantities, and to power **"Cook It Your Way"** recipe adaptation.

---

## Architecture & Pipeline

1. **Video Input (`POST /api/upload` or `POST /api/upload-youtube`)**: Accepts an MP4 upload or YouTube URL, stores the video locally for frame/audio extraction, and uploads it to **Amazon S3** when AWS credentials are configured.
2. **Media Extraction (`FFmpeg` + `OpenCV`)**: Extracts a 16kHz mono WAV audio track via FFmpeg (`imageio-ffmpeg` fallback included) and samples representative JPEG frames via OpenCV.
3. **Speech Recognition (`Amazon Transcribe` or `faster-whisper`)**: Produces timestamped transcript segments in English, Hindi, or Tamil.
4. **Visual Frame Analysis (`Amazon Bedrock`, `Google Gemini`, or `Ollama`)**: Extracts physical actions, visible ingredients, and visual cooking cues per frame.
5. **Multimodal Synthesis (`Strands Agents`)**: Combines transcript and visual evidence into validated `RecipeSchema` JSON—explicitly flagging uncertain quantities or durations.
6. **Personalization & Validation (`RecipeAdaptationService` + `RecipeValidationService`)**: Adapts the extracted recipe to user preferences, generates a change summary, validates dietary/safety rules, and persists both original and personalized versions in SQLite.

---

## Provider Modes (`AI_PROVIDER` & `DEMO_MODE`)

| Setting | Behavior |
|---|---|
| `DEMO_MODE=false` | Strictly enforces the **AWS** pipeline (S3 + Amazon Transcribe + Amazon Bedrock + Strands Agent). Fails with HTTP `503` if AWS credentials are missing. |
| `AI_PROVIDER=auto` *(default)* | Uses **AWS** if AWS credentials are present → else **Gemini** if `GEMINI_API_KEY` is set → else **Local** (`faster-whisper` + Ollama). |
| `AI_PROVIDER=gemini` | Uses `faster-whisper` + **Google Gemini** (`GEMINI_MODEL`) for frame vision, Strands Agent synthesis, and recipe adaptation (still uploads to S3 if AWS S3 credentials are configured). |
| `AI_PROVIDER=local` | Uses `faster-whisper` + local **Ollama** (`OLLAMA_BASE_URL`). Fails explicitly at the unavailable stage if no vision model is reachable. |

---

## Prerequisites

- **Python** 3.11+ (tested on 3.14)
- **Node.js** 18+ and **npm**
- **FFmpeg**: Uses system `ffmpeg` if available, or automatically falls back to bundled `imageio-ffmpeg`.
- **AI Provider** (choose one):
  - **AWS Account**: S3 bucket + IAM permissions for S3, Amazon Transcribe, and Amazon Bedrock.
  - **Google Gemini API Key**: From Google AI Studio (`GEMINI_API_KEY`).
  - **Local Ollama**: Running on `http://localhost:11434` with a vision model (e.g., `ollama pull llava` or `ollama pull llama3.2-vision`).

---

## Setup Instructions

### 1. Configure Environment Variables

Copy the sample environment file to `.env`:

```bash
cp .env.example .env
```

Key variables in `.env`:

| Variable | Description | Default |
|---|---|---|
| `AI_PROVIDER` | `auto`, `aws`, `gemini`, or `local` | `auto` |
| `DEMO_MODE` | `auto` or `false` (`false` enforces AWS-only) | `auto` |
| `AWS_REGION` | AWS region for S3, Transcribe, and Bedrock | `us-east-1` |
| `AWS_ACCESS_KEY_ID` | IAM access key ID | _(empty)_ |
| `AWS_SECRET_ACCESS_KEY` | IAM secret access key | _(empty)_ |
| `S3_BUCKET_NAME` | Target S3 bucket for video/audio uploads | `andaaz-se-videos` |
| `S3_PREFIX` | Key prefix inside the S3 bucket | `uploads/` |
| `BEDROCK_VISION_MODEL_ID` | Bedrock multimodal model for frame analysis | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `BEDROCK_AGENT_MODEL_ID` | Bedrock model used by Strands Agent | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `GEMINI_API_KEY` | Google Gemini API key | _(empty)_ |
| `GEMINI_MODEL` | Gemini model for vision, synthesis & adaptation | `gemini-2.5-flash` |
| `LOCAL_WHISPER_MODEL` | Local `faster-whisper` model size (`base`, `small`, `medium`) | `base` |
| `OLLAMA_BASE_URL` | Local Ollama server URL | `http://localhost:11434` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |

### 2. Backend Setup

```bash
python -m venv backend/.venv
# Windows PowerShell:
backend\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source backend/.venv/bin/activate

pip install -r backend/requirements.txt
```

### 3. Frontend Setup

```bash
cd frontend
npm install
```

---

## Running the Application

### Start Backend (FastAPI)

From `backend/` (with virtual environment activated):

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Start Frontend (Vite)

From `frontend/`:

```bash
npm run dev
# Or expose on your local network for mobile testing:
npm run dev -- --host 0.0.0.0
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

From `backend/`:

```bash
pytest tests -v
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Returns service health, active pipeline `mode` (`aws`, `gemini`, or `local`), and config flags |
| `POST` | `/api/upload` | Accepts `multipart/form-data` MP4 video, uploads to S3 (when configured), returns `video_id` |
| `POST` | `/api/upload-youtube` | Imports a YouTube video/Shorts URL via `yt-dlp`, uploads to S3 (when configured), returns `video_id` |
| `GET` | `/api/video/{video_id}` | Streams the imported/uploaded MP4 video for preview and timestamp seeking |
| `POST` | `/api/process/{video_id}` | Queues asynchronous processing pipeline (with optional `preferences` and `language`) |
| `GET` | `/api/status/{video_id}` | Returns current `stage`, `progress` (`0-100`), `status`, `frames_extracted`, `transcript_count`, and `error` |
| `GET` | `/api/result/{video_id}` | Returns structured `recipe`, optional `personalized` recipe, `transcript`, and `visual_observations` |
| `GET` | `/api/preferences` | Returns saved default `CookingPreferences` for the current user (`X-User-Id`) |
| `PUT` | `/api/preferences` | Saves default `CookingPreferences` for the current user (`X-User-Id`) |
| `POST` | `/api/personalize/{video_id}` | Adapts and validates a completed recipe using `CookingPreferences` |

---

## Required AWS IAM Permissions (AWS Mode)

Attach a policy allowing:
- `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` on your `S3_BUCKET_NAME`
- `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`
- `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream` on your Bedrock vision and agent model ARNs

> **Note:** If your AWS account is part of an AWS Organization, ensure no Service Control Policy (SCP) explicitly denies `transcribe:*` or `bedrock:*` in your chosen `AWS_REGION`.
