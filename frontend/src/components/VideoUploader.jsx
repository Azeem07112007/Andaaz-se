import { useRef, useState } from 'react';
import { UploadCloud, Film, Play, X, FileVideo } from 'lucide-react';

export default function VideoUploader({
  selectedFile,
  previewUrl,
  onFileSelect,
  onClearFile,
  onSubmit,
  isUploading,
  isProcessing,
  videoRef,
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) {
      onFileSelect(file);
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      onFileSelect(file);
    }
  };

  const busy = isUploading || isProcessing;

  return (
    <div className="relative overflow-hidden bg-gradient-to-b from-navy to-navy/90 rounded-3xl border border-glacier/15 p-6 sm:p-8 shadow-2xl shadow-midnight/60">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-glacier">
            Step 1 &bull; Video Input
          </span>
          <h2 className="font-display text-xl sm:text-2xl font-bold text-softwhite mt-0.5">
            Upload Your Cooking Demonstration
          </h2>
        </div>

        {selectedFile && !busy && (
          <button
            type="button"
            onClick={onClearFile}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-bluegrey hover:text-ice px-3 py-1.5 rounded-lg bg-midnight/60 hover:bg-midnight transition-colors"
          >
            <X className="w-3.5 h-3.5" />
            Change Video
          </button>
        )}
      </div>

      {!selectedFile ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click();
          }}
          className={`group cursor-pointer rounded-2xl border-2 border-dashed p-10 sm:p-14 text-center transition-all duration-200 ${
            isDragging
              ? 'border-glacier bg-glacier/10 shadow-[inset_0_0_40px_rgba(157,217,243,0.12)]'
              : 'border-glacier/40 bg-midnight/50 hover:border-glacier hover:bg-midnight/80'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept="video/mp4,.mp4"
            onChange={handleFileChange}
            className="hidden"
          />

          <div className="mx-auto w-14 h-14 rounded-2xl bg-glacier/15 text-glacier flex items-center justify-center mb-4 group-hover:scale-105 group-hover:bg-glacier group-hover:text-midnight transition-all duration-200">
            <UploadCloud className="w-7 h-7" />
          </div>

          <p className="font-display text-base sm:text-lg font-semibold text-softwhite">
            Drag and drop your MP4 cooking video, or{' '}
            <span className="text-glacier underline decoration-glacier/40 underline-offset-4">
              browse files
            </span>
          </p>
          <p className="text-sm text-bluegrey mt-2 max-w-md mx-auto">
            Andaaz Se extracts audio and key visual frames to synthesize a complete,
            timestamped recipe.
          </p>

          <div className="mt-5 inline-flex flex-wrap items-center justify-center gap-3 text-xs text-ice/80">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-navy">
              <FileVideo className="w-3.5 h-3.5 text-glacier" />
              Supported: MP4
            </span>
            <span className="px-3 py-1 rounded-full bg-navy">
              Max size: 250 MB
            </span>
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="rounded-2xl overflow-hidden bg-midnight shadow-inner aspect-video">
            <video
              ref={videoRef}
              src={previewUrl}
              controls
              className="w-full h-full object-contain"
            />
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-midnight/75 rounded-2xl p-4">
            <div className="flex items-center gap-3.5 min-w-0">
              <div className="p-2.5 rounded-xl bg-glacier/15 text-glacier shrink-0">
                <Film className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-softwhite truncate">
                  {selectedFile.name}
                </p>
                <p className="text-xs text-bluegrey mt-0.5">
                  {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB &bull; MP4 Video Ready
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled={busy}
              onClick={onSubmit}
              className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-glacier hover:bg-ice disabled:bg-bluegrey/25 disabled:text-bluegrey text-midnight text-sm font-semibold shadow-[0_0_20px_rgba(157,217,243,0.18)] transition-all duration-200 shrink-0"
            >
              <Play className="w-4 h-4" />
              <span>
                {isUploading
                  ? 'Uploading...'
                  : isProcessing
                    ? 'Processing...'
                    : 'Generate Recipe'}
              </span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
