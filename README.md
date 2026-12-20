# Andaaz Se — AI Cooking Demonstration to Recipe Generator

**Andaaz Se** converts cooking demonstration videos into structured, beginner-friendly recipes by fusing **what the cook says** (Amazon Transcribe), **what the cook physically does** (FFmpeg + OpenCV + Amazon Bedrock multimodal vision), and **multimodal AI orchestration** (Strands Agents).

---

## Architecture & Workflow

1. **Video Upload (`POST /api/upload`)**: Accepts an MP4 cooking video, stores it locally for processing, and uploads it to **Amazon S3** (or enters **Demo Mode** if AWS credentials are not configured).
2. **Media Extraction (`FFmpeg` + `OpenCV`)**: Extracts a 16kHz mono WAV audio track via FFmpeg and samples representative video frames at configurable intervals via OpenCV.
3. **Speech Recognition (`Amazon Transcribe`)**: Uploads the extracted audio to S3 and runs an Amazon Transcribe job to produce timestamped speech segments.
4. **Visual Frame Analysis (`Amazon Bedrock`)**: Sends sampled frames to a multimodal Bedrock model (`anthropic.claude-3-5-sonnet-20241022-v2:0` by default) to identify physical cooking actions, visible ingredients, and visual cues (texture, colour, sizzling, browning).
5. **Multimodal Synthesis (`Strands Agents`)**: A Strands Agent with custom inspection tools combines the timestamped transcript, visual observations, ingredients, and actions into validated structured recipe JSON—never inventing missing quantities, temperatures, or durations.
6. **Frontend (`React + Vite + Tailwind CSS`)**: Displays the video preview, live pipeline progress, clickable timestamped transcript & visual cues, structured recipe, and explicit uncertainty indicators.

---

## Prerequisites

- **Python** 3.11+ (tested on 3.14)
- **Node.js** 18+ and **npm**
- **AWS Account** (optional—runs in clearly labeled **Demo Mode** without AWS credentials)
  - S3 bucket
  - Amazon Transcribe access
  - Amazon Bedrock model access enabled for your chosen multimodal model (e.g. Claude 3.5 Sonnet)
- **FFmpeg**: Uses system `ffmpeg` if available, or automatically falls back to the bundled `imageio-ffmpeg` binary.

---

## Setup Instructions

### 1. Configure Environment Variables

Copy the sample environment file and add your AWS credentials (leave blank to run in Demo Mode):

```bash
cp .env.example .env
```

Key variables in `.env`:

| Variable | Description | Default |
|---|---|---|
| `AWS_REGION` | AWS region for S3, Transcribe, and Bedrock | `us-east-1` |
| `AWS_ACCESS_KEY_ID` | IAM access key ID | _(empty -> Demo Mode)_ |
| `AWS_SECRET_ACCESS_KEY` | IAM secret access key | _(empty -> Demo Mode)_ |
| `S3_BUCKET_NAME` | Target S3 bucket for video/audio uploads | `andaaz-se-videos` |
| `S3_PREFIX` | Key prefix inside the S3 bucket | `uploads/` |
| `BEDROCK_VISION_MODEL_ID` | Bedrock multimodal model for frame analysis | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `BEDROCK_AGENT_MODEL_ID` | Bedrock model used by Strands Agent | `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `DEMO_MODE` | `auto`, `true`, or `false` | `auto` |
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
pytest -v
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Returns service health and active mode (`aws` or `demo`) |
| `POST` | `/api/upload` | Accepts `multipart/form-data` MP4 video, uploads to S3 (in AWS mode), returns `video_id` |
| `POST` | `/api/process/{video_id}` | Queues asynchronous processing pipeline (FFmpeg, OpenCV, Transcribe, Bedrock, Strands Agent) |
| `GET` | `/api/status/{video_id}` | Returns current stage, progress (`0-100`), status, and any error |
| `GET` | `/api/result/{video_id}` | Returns structured recipe JSON, timestamped transcript, and visual observations |

---

## Required AWS IAM Permissions

Attach a policy allowing:
- `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` on your `S3_BUCKET_NAME`
- `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`
- `bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream` on your Bedrock vision and agent model ARNs

---

## Known Limitations

- **In-memory job store**: Job state is stored in memory for MVP simplicity; restarting the backend clears active/completed job records.
- **Synchronous video duration limits**: Very long videos (>15–20 minutes) may exceed default Transcribe polling timeouts or frame sampling budgets (`MAX_FRAMES=16`).
- **Demo Mode**: When AWS credentials are unavailable (`DEMO_MODE=auto`), uploaded videos are accepted and return a clearly labeled sample recipe (Paneer Bhurji) instead of running live AWS inference.
