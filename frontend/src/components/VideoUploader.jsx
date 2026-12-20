import { useRef, useState } from 'react';
import {
  UploadCloud,
  Film,
  Sparkles,
  X,
  FileVideo,
  HardDrive,
  Link2,
  Languages,
  Youtube,
} from 'lucide-react';

const LANGUAGE_OPTIONS = [
  { value: 'auto', label: 'Auto-detect' },
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'Hindi' },
  { value: 'ta', label: 'Tamil' },
];

export default function VideoUploader({
  inputMode,
  onInputModeChange,
  selectedFile,
  youtubeUrl,
  onYouTubeUrlChange,
  previewUrl,
  onFileSelect,
  onClearFile,
  onSubmit,
  isUploading,
  isProcessing,
  videoRef,
  language,
  onLanguageChange,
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
  const hasActiveSource = inputMode === 'file' ? Boolean(selectedFile) : Boolean(previewUrl);

  return (
    <div className="relative overflow-hidden bg-white rounded-3xl border border-borderwarm p-5 sm:p-8 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta">
            Step 1 &bull; Video Input
          </span>
          <h2 className="font-display text-2xl sm:text-[1.75rem] font-bold text-espresso mt-0.5">
            Add Your Cooking Video
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!busy && (
            <div className="inline-flex rounded-xl bg-sand p-1 border border-borderwarm">
              <button
                type="button"
                onClick={() => onInputModeChange('youtube')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  inputMode === 'youtube'
                    ? 'bg-white text-terracotta shadow-sm'
                    : 'text-warmgrey hover:text-espresso'
                }`}
              >
                <Youtube className="w-3.5 h-3.5" />
                YouTube Link
              </button>
              <button
                type="button"
                onClick={() => onInputModeChange('file')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  inputMode === 'file'
                    ? 'bg-white text-terracotta shadow-sm'
                    : 'text-warmgrey hover:text-espresso'
                }`}
              >
                <UploadCloud className="w-3.5 h-3.5" />
                Upload MP4
              </button>
            </div>
          )}

          {hasActiveSource && !busy && (
            <button
              type="button"
              onClick={onClearFile}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-warmgrey hover:text-terracotta px-3 py-2 rounded-xl bg-cream hover:bg-terracotta-light border border-borderwarm transition-colors"
            >
              <X className="w-3.5 h-3.5" />
              Reset
            </button>
          )}
        </div>
      </div>

      {/* Spoken Language Selector */}
      <div className="mb-5 flex flex-wrap items-center gap-2 sm:gap-3 bg-cream/80 rounded-2xl border border-borderwarm px-4 py-3">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-espresso">
          <Languages className="w-4 h-4 text-sage-dark" />
          Video Language:
        </span>
        <div className="flex flex-wrap gap-1.5">
          {LANGUAGE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              disabled={busy}
              onClick={() => onLanguageChange(opt.value)}
              className={`px-3 py-1 rounded-lg text-xs font-semibold border transition-all ${
                language === opt.value
                  ? 'bg-sage text-white border-sage shadow-sm'
                  : 'bg-white text-espresso border-borderwarm hover:border-sage/50'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {inputMode === 'youtube' && !previewUrl ? (
        <div className="rounded-2xl border-2 border-dashed border-terracotta/35 bg-cream/70 p-6 sm:p-10">
          <div className="max-w-xl mx-auto text-center">
            <div className="mx-auto w-14 h-14 rounded-2xl bg-terracotta-light text-terracotta flex items-center justify-center mb-4 shadow-sm">
              <Youtube className="w-7 h-7" />
            </div>
            <p className="font-display text-lg sm:text-xl font-semibold text-espresso">
              Paste a YouTube Cooking Video Link
            </p>
            <p className="text-sm text-warmgrey mt-1.5 leading-relaxed">
              No need to download the video—paste any YouTube video or Shorts URL and we will
              extract the recipe automatically.
            </p>

            <div className="mt-5 flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Link2 className="w-4 h-4 text-warmgrey absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="url"
                  value={youtubeUrl}
                  disabled={busy}
                  onChange={(e) => onYouTubeUrlChange(e.target.value)}
                  placeholder="https://www.youtube.com/watch?v=..."
                  className="w-full rounded-xl bg-white border border-borderwarm pl-10 pr-4 py-3 text-sm text-espresso placeholder:text-warmgrey/70 focus:outline-none focus:border-terracotta focus:ring-2 focus:ring-terracotta/15"
                />
              </div>

              <button
                type="button"
                disabled={busy || !youtubeUrl.trim()}
                onClick={onSubmit}
                className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-terracotta hover:bg-terracotta-dark disabled:bg-warmgrey/30 disabled:text-warmgrey text-white text-sm font-semibold shadow-md shadow-terracotta/20 transition-all duration-200 shrink-0"
              >
                <Sparkles className="w-4 h-4" />
                <span>
                  {isUploading
                    ? 'Importing Video...'
                    : isProcessing
                      ? 'Generating Recipe...'
                      : 'Generate Recipe'}
                </span>
              </button>
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5 text-xs text-warmgrey">
              <span className="px-3 py-1 rounded-full bg-white border border-borderwarm font-medium">
                Supports YouTube &amp; Shorts
              </span>
              <span className="px-3 py-1 rounded-full bg-white border border-borderwarm font-medium">
                Recommended under 10 min
              </span>
            </div>
          </div>
        </div>
      ) : inputMode === 'file' && !selectedFile ? (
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
          className={`group cursor-pointer rounded-2xl border-2 border-dashed p-8 sm:p-14 text-center transition-all duration-200 ${
            isDragging
              ? 'border-terracotta bg-terracotta-light/70 shadow-inner'
              : 'border-terracotta/35 bg-cream/70 hover:border-terracotta hover:bg-terracotta-light/35'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept="video/mp4,.mp4"
            onChange={handleFileChange}
            className="hidden"
          />

          <div className="mx-auto w-16 h-16 rounded-2xl bg-terracotta-light text-terracotta flex items-center justify-center mb-5 group-hover:scale-105 group-hover:bg-terracotta group-hover:text-white transition-all duration-200 shadow-sm">
            <UploadCloud className="w-8 h-8" />
          </div>

          <p className="font-display text-lg sm:text-xl font-semibold text-espresso">
            Drag and drop your cooking video here
          </p>
          <p className="text-sm text-warmgrey mt-2 max-w-md mx-auto leading-relaxed">
            Andaaz Se extracts spoken audio and key visual frames to craft a structured,
            beginner-friendly recipe.
          </p>

          <div className="mt-5">
            <span className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-terracotta group-hover:bg-terracotta-dark text-white text-sm font-semibold shadow-sm transition-colors">
              <UploadCloud className="w-4 h-4" />
              Browse MP4 File
            </span>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-center gap-3 text-xs text-warmgrey">
            <span className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-white border border-borderwarm font-medium">
              <FileVideo className="w-3.5 h-3.5 text-terracotta" />
              Supported format: MP4
            </span>
            <span className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-white border border-borderwarm font-medium">
              <HardDrive className="w-3.5 h-3.5 text-sage" />
              Maximum size: 250 MB
            </span>
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="rounded-2xl overflow-hidden bg-espresso/95 border border-borderwarm shadow-inner aspect-video">
            <video
              ref={videoRef}
              src={previewUrl}
              controls
              playsInline
              className="w-full h-full object-contain"
            />
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-cream rounded-2xl border border-borderwarm p-4 sm:p-5">
            <div className="flex items-center gap-3.5 min-w-0">
              <div className="w-11 h-11 rounded-xl bg-terracotta-light text-terracotta flex items-center justify-center shrink-0">
                {inputMode === 'youtube' ? (
                  <Youtube className="w-5 h-5" />
                ) : (
                  <Film className="w-5 h-5" />
                )}
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-espresso truncate">
                  {selectedFile ? selectedFile.name : youtubeUrl}
                </p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-warmgrey mt-0.5">
                  {selectedFile ? (
                    <span>{(selectedFile.size / (1024 * 1024)).toFixed(2)} MB</span>
                  ) : (
                    <span>YouTube Video Imported</span>
                  )}
                  <span>&bull;</span>
                  <span className="inline-flex items-center gap-1 text-sage-dark font-medium">
                    Ready
                  </span>
                </div>
              </div>
            </div>

            {selectedFile && (
              <button
                type="button"
                disabled={busy}
                onClick={onSubmit}
                className="inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl bg-terracotta hover:bg-terracotta-dark disabled:bg-warmgrey/30 disabled:text-warmgrey text-white text-sm font-semibold shadow-md shadow-terracotta/20 hover:shadow-lg transition-all duration-200 shrink-0"
              >
                <Sparkles className="w-4 h-4" />
                <span>
                  {isUploading
                    ? 'Uploading Video...'
                    : isProcessing
                      ? 'Generating Recipe...'
                      : 'Generate Recipe'}
                </span>
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
