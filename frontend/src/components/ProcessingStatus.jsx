import { CheckCircle2, Loader2, AlertCircle } from 'lucide-react';

const STAGES = [
  { key: 'uploaded', label: 'Upload & Storage' },
  { key: 'extracting_media', label: 'FFmpeg Audio & OpenCV Frames' },
  { key: 'transcribing', label: 'Speech Recognition' },
  { key: 'analyzing_frames', label: 'Multimodal Frame Vision' },
  { key: 'synthesizing_recipe', label: 'Strands Agent Synthesis' },
  { key: 'completed', label: 'Structured Recipe Ready' },
];

export default function ProcessingStatus({ statusData, uploadInfo }) {
  if (!statusData && !uploadInfo) return null;

  const currentStage = statusData?.stage || 'uploaded';
  const progress = statusData?.progress ?? 10;
  const isFailed = statusData?.status === 'failed';
  const isCompleted = statusData?.status === 'completed';
  const currentIndex = STAGES.findIndex((s) => s.key === currentStage);

  return (
    <div className="bg-navy rounded-3xl border border-glacier/10 p-6 sm:p-8 shadow-xl shadow-midnight/50">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-glacier">
            Step 2 &bull; Pipeline Status
          </span>
          <h2 className="font-display text-lg sm:text-xl font-bold text-softwhite mt-0.5">
            {statusData?.message || uploadInfo?.message}
          </h2>
        </div>

        <span
          className={`px-3.5 py-1.5 rounded-full text-xs font-semibold ${
            isCompleted
              ? 'bg-glacier text-midnight'
              : isFailed
                ? 'bg-midnight text-ice border border-glacier/30'
                : 'bg-glacier/15 text-glacier'
          }`}
        >
          {progress}% &bull; {statusData?.status || 'uploaded'}
        </span>
      </div>

      <div className="w-full h-2.5 bg-midnight rounded-full overflow-hidden mb-6">
        <div
          className={`h-full transition-all duration-500 rounded-full ${
            isFailed
              ? 'bg-bluegrey/60'
              : 'bg-gradient-to-r from-glacier to-ice'
          }`}
          style={{ width: `${progress}%` }}
        />
      </div>

      {isFailed && statusData?.error && (
        <div className="mb-5 p-4 rounded-2xl bg-midnight/85 border border-glacier/25 text-ice text-sm flex items-start gap-3">
          <AlertCircle className="w-4 h-4 text-glacier mt-0.5 shrink-0" />
          <div className="space-y-1">
            <p className="font-semibold text-softwhite">
              Pipeline stopped at stage: {currentStage}
            </p>
            <p className="text-bluegrey leading-relaxed">{statusData.error}</p>
            {(statusData.frames_extracted > 0 || statusData.transcript_count > 0) && (
              <p className="text-xs text-ice/80 pt-1">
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
              className={`flex items-center gap-3 px-3.5 py-3 rounded-xl text-xs font-medium transition-all duration-200 ${
                isDone
                  ? 'bg-glacier/12 text-ice'
                  : isActive
                    ? 'bg-midnight text-softwhite ring-1 ring-glacier/50'
                    : isFailedStage
                      ? 'bg-midnight text-ice ring-1 ring-bluegrey/40'
                      : 'bg-midnight/50 text-bluegrey'
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="w-4 h-4 text-glacier shrink-0" />
              ) : isActive ? (
                <Loader2 className="w-4 h-4 text-glacier animate-spin shrink-0" />
              ) : isFailedStage ? (
                <AlertCircle className="w-4 h-4 text-ice shrink-0" />
              ) : (
                <span className="w-4 h-4 rounded-full border border-bluegrey/35 shrink-0" />
              )}
              <span className="truncate">{stage.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
