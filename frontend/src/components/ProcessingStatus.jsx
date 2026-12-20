import { CheckCircle2, Loader2, AlertCircle } from 'lucide-react';

const STAGES = [
  { key: 'uploaded', label: 'Upload & Storage' },
  { key: 'extracting_media', label: 'FFmpeg Audio & OpenCV Frames' },
  { key: 'transcribing', label: 'Speech Recognition' },
  { key: 'analyzing_frames', label: 'Multimodal Frame Vision' },
  { key: 'synthesizing_recipe', label: 'Recipe Synthesis' },
  { key: 'adapting_recipe', label: 'Cook It Your Way Adaptation' },
  { key: 'completed', label: 'Structured Recipe Ready' },
];

function cleanStatusMessage(msg) {
  if (!msg) return '';
  return msg
    .replace(/\s*\([^)]*(?:Gemini|Strands|AWS|Ollama)[^)]*\)/gi, '')
    .replace(/\s+\./g, '.')
    .trim();
}

export default function ProcessingStatus({ statusData, uploadInfo }) {
  if (!statusData && !uploadInfo) return null;

  const currentStage = statusData?.stage || 'uploaded';
  const progress = statusData?.progress ?? 10;
  const isFailed = statusData?.status === 'failed';
  const isCompleted = statusData?.status === 'completed';
  const currentIndex = STAGES.findIndex((s) => s.key === currentStage);

  return (
    <div className="bg-white rounded-3xl border border-borderwarm p-6 sm:p-8 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta">
            Step 2 &bull; Pipeline Status
          </span>
          <h2 className="font-display text-xl sm:text-2xl font-bold text-espresso mt-0.5">
            {cleanStatusMessage(statusData?.message || uploadInfo?.message)}
          </h2>
        </div>

        <span
          className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border ${
            isCompleted
              ? 'bg-sage-light text-sage-dark border-sage/30'
              : isFailed
                ? 'bg-terracotta-light text-terracotta-dark border-terracotta/30'
                : 'bg-terracotta-light text-terracotta border-terracotta/25'
          }`}
        >
          {progress}% &bull; {statusData?.status || 'uploaded'}
        </span>
      </div>

      {/* Clean Light Progress Bar */}
      <div className="w-full h-3 bg-sand rounded-full overflow-hidden mb-6 border border-borderwarm/70">
        <div
          className={`h-full transition-all duration-500 rounded-full ${
            isFailed
              ? 'bg-terracotta/60'
              : isCompleted
                ? 'bg-sage'
                : 'bg-gradient-to-r from-terracotta to-sage'
          }`}
          style={{ width: `${progress}%` }}
        />
      </div>

      {isFailed && statusData?.error && (
        <div className="mb-6 p-4 rounded-2xl bg-terracotta-light/80 border border-terracotta/30 text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-terracotta mt-0.5 shrink-0" />
          <div className="space-y-1">
            <p className="font-semibold text-espresso">
              Pipeline stopped at stage: {currentStage}
            </p>
            <p className="text-warmgrey leading-relaxed break-words">{statusData.error}</p>
            {(statusData.frames_extracted > 0 || statusData.transcript_count > 0) && (
              <p className="text-xs text-espresso/80 pt-1 font-medium">
                Completed before failure: {statusData.frames_extracted} frames extracted,{' '}
                {statusData.transcript_count} transcript segments captured.
              </p>
            )}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {STAGES.map((stage, idx) => {
          const isDone = isCompleted || (currentIndex > idx && !isFailed);
          const isActive = currentIndex === idx && !isCompleted && !isFailed;
          const isFailedStage = isFailed && currentIndex === idx;

          return (
            <div
              key={stage.key}
              className={`flex items-center gap-3 px-4 py-3.5 rounded-xl text-xs font-medium border transition-all duration-200 ${
                isDone
                  ? 'bg-sage-light border-sage/25 text-sage-dark'
                  : isActive
                    ? 'bg-terracotta-light border-terracotta/40 text-terracotta-dark ring-1 ring-terracotta/25'
                    : isFailedStage
                      ? 'bg-terracotta-light/80 border-terracotta/40 text-terracotta-dark'
                      : 'bg-cream border-borderwarm text-warmgrey'
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="w-4 h-4 text-sage shrink-0" />
              ) : isActive ? (
                <Loader2 className="w-4 h-4 text-terracotta animate-spin shrink-0" />
              ) : isFailedStage ? (
                <AlertCircle className="w-4 h-4 text-terracotta shrink-0" />
              ) : (
                <span className="w-4 h-4 rounded-full border-2 border-borderwarm bg-white shrink-0" />
              )}
              <span className="truncate">{stage.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
