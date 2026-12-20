# Andaaz Se — AI Cooking Demonstration to Recipe Generator

**Andaaz Se** converts cooking demonstration videos into structured, beginner-friendly recipes by fusing **what the cook says** (speech recognition), **what the cook physically does** (FFmpeg + OpenCV + multimodal vision), and **agentic synthesis** (Strands Agents).

Every uploaded video is processed dynamically—never from hardcoded or static recipe templates.

---

## Architecture & Workflow

1. **Video Upload (`POST /api/upload`)**: Accepts an MP4 cooking video, stores it locally for processing, and uploads it to **Amazon S3** when AWS S3 credentials are configured.
2. **Media Extraction (`FFmpeg` + `OpenCV`)**: Extracts a 16kHz mono WAV audio track via FFmpeg (`imageio-ffmpeg` fallback included) and samples representative JPEG frames via OpenCV.
3. **Speech Recognition (`Amazon Transcribe` or `faster-whisper`)**:
   - **AWS mode**: Uploads `audio.wav` to S3 and runs an Amazon Transcribe job (`en-US`, `en-IN`, `hi-IN`).
   - **Gemini / Local mode**: Transcribes `audio.wav` locally using `faster-whisper`.
4. **Visual Frame Analysis (`Amazon Bedrock`, `Google Gemini`, or `Ollama`)**: Sends sampled frames in batches to a multimodal vision model to identify physical cooking actions, visible ingredients, and visual cooking cues (texture, colour, sizzling, browning).
5. **Multimodal Synthesis (`Strands Agents`)**: A Strands Agent equipped with custom `@tool` functions (`get_observed_ingredients`, `get_cooking_actions`, `get_timestamped_transcript`) combines the timestamped transcript and visual observations into validated `RecipeSchema` JSON—never inventing missing quantities, temperatures, or durations.
6. **Frontend (`React + Vite + Tailwind CSS`)**: Midnight Navy & Glacier Blue UI featuring drag-and-drop MP4 upload, video preview, live pipeline progress, clickable timestamped transcript & visual cues, structured recipe view, uncertainty callouts, and JSON export.

---

## Provider Modes (`AI_PROVIDER` & `DEMO_MODE`)

| Setting | Behavior |
|---|---|
| `DEMO_MODE=false` | Strictly enforces the **AWS** pipeline (S3 + Amazon Transcribe + Amazon Bedrock + Strands Agent). Fails with HTTP `503` if AWS credentials are missing. |
| `AI_PROVIDER=auto` *(default)* | Uses **AWS** if AWS credentials are present → else **Gemini** if `GEMINI_API_KEY` is set → else **Local** (`faster-whisper` + Ollama). |
| `AI_PROVIDER=gemini` | Uses `faster-whisper` + **Google Gemini** (`GEMINI_MODEL`) for frame vision and Strands Agent synthesis (still uploads to S3 if AWS S3 credentials are configured). |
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
| `GEMINI_MODEL` | Gemini model for vision & Strands Agent | `gemini-2.5-flash` |
| `LOCAL_WHISPER_MODEL` | Local `faster-whisper` model size | `base` |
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
| `POST` | `/api/process/{video_id}` | Queues asynchronous processing pipeline and returns immediately |
| `GET` | `/api/status/{video_id}` | Returns current `stage`, `progress` (`0-100`), `status`, `frames_extracted`, `transcript_count`, and `error` |
| `GET` | `/api/result/{video_id}` | Returns structured `recipe` JSON, timestamped `transcript`, and `visual_observations` |

---

## Required AWS IAM Permissions (AWS Mode)

Attach a policy allowing:
- `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` on your `S3_BUCKET_NAME`
- `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`
- `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream` on your Bedrock vision and agent model ARNs

---

## Known Limitations

- **In-memory job store**: Job state is stored in memory for MVP simplicity; restarting the backend clears active/completed job records.
- **Video duration & frame cap**: Very long videos may exceed default Transcribe polling timeouts (`300s`) or the frame sampling budget (`MAX_FRAMES=16`).
- **Local mode requirements**: Running without AWS or Gemini requires a local Ollama server with a vision-capable model installed; if unavailable, the pipeline stops at `analyzing_frames` with an explicit error rather than fabricating output.
