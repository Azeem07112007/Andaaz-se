import { useEffect, useRef, useState } from 'react';
import { AlertCircle, ChefHat } from 'lucide-react';
import {
  fetchHealth,
  getProcessingStatus,
  getRecipeResult,
  startProcessing,
  uploadVideo,
} from './api/client';
import LandingHero from './components/LandingHero';
import VideoUploader from './components/VideoUploader';
import ProcessingStatus from './components/ProcessingStatus';
import TranscriptPanel from './components/TranscriptPanel';
import RecipeView from './components/RecipeView';

export default function App() {
  const workspaceRef = useRef(null);
  const videoRef = useRef(null);

  const [modeInfo, setModeInfo] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadInfo, setUploadInfo] = useState(null);
  const [statusData, setStatusData] = useState(null);
  const [resultData, setResultData] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    fetchHealth()
      .then(setModeInfo)
      .catch(() => {
        // Backend may still be starting
      });
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileSelect = (file) => {
    setErrorMsg('');
    setUploadInfo(null);
    setStatusData(null);
    setResultData(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleClearFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl('');
    setUploadInfo(null);
    setStatusData(null);
    setResultData(null);
    setErrorMsg('');
  };

  const handleSeekVideo = (seconds) => {
    if (videoRef.current && typeof seconds === 'number' && !Number.isNaN(seconds)) {
      videoRef.current.currentTime = seconds;
      videoRef.current.play().catch(() => {});
    }
  };

  const scrollToWorkspace = () => {
    workspaceRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSubmit = async () => {
    if (!selectedFile) return;
    setErrorMsg('');
    setResultData(null);
    setIsUploading(true);

    try {
      const uploaded = await uploadVideo(selectedFile);
      setUploadInfo(uploaded);
      setIsUploading(false);
      setIsProcessing(true);

      await startProcessing(uploaded.video_id);

      const poll = async () => {
        const status = await getProcessingStatus(uploaded.video_id);
        setStatusData(status);

        if (status.status === 'completed') {
          const finalResult = await getRecipeResult(uploaded.video_id);
          setResultData(finalResult);
          setIsProcessing(false);
          return;
        }
        if (status.status === 'failed') {
          setIsProcessing(false);
          setErrorMsg(status.error || 'Video processing failed.');
          return;
        }

        setTimeout(poll, 1200);
      };

      await poll();
    } catch (err) {
      setIsUploading(false);
      setIsProcessing(false);
      setErrorMsg(err.message || 'An unexpected error occurred.');
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-midnight text-softwhite">
      {/* Navigation Bar */}
      <header className="sticky top-0 z-30 bg-navy/85 backdrop-blur-md border-b border-glacier/10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-glacier/15 flex items-center justify-center text-glacier">
              <ChefHat className="w-5 h-5" />
            </div>
            <div>
              <span className="font-display font-bold text-base tracking-tight text-softwhite">
                Andaaz Se
              </span>
              <span className="hidden sm:inline-block ml-2.5 text-xs text-bluegrey border-l border-bluegrey/25 pl-2.5">
                Multimodal Culinary AI
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {modeInfo && (
              <span className="hidden sm:inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-midnight/80 text-xs font-medium text-ice">
                <span className="w-1.5 h-1.5 rounded-full bg-glacier" />
                {modeInfo.mode === 'aws'
                  ? `AWS · ${modeInfo.aws_region}`
                  : modeInfo.mode === 'gemini'
                    ? 'Gemini AI Mode'
                    : 'Local Processing'}
              </span>
            )}
            <button
              type="button"
              onClick={scrollToWorkspace}
              className="px-4 py-2 rounded-xl bg-glacier hover:bg-ice text-midnight text-xs font-semibold transition-all duration-200"
            >
              Upload Video
            </button>
          </div>
        </div>
      </header>

      <LandingHero modeInfo={modeInfo} onGetStarted={scrollToWorkspace} />

      <main
        ref={workspaceRef}
        className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 lg:px-8 pb-16 pt-4 space-y-8"
      >
        {errorMsg && (
          <div className="rounded-2xl bg-navy p-4 flex items-start gap-3 text-sm text-ice border border-glacier/30 shadow-lg shadow-midnight/50">
            <AlertCircle className="w-5 h-5 text-glacier shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold text-softwhite">Processing Error</p>
              <p className="text-bluegrey mt-0.5 leading-relaxed">{errorMsg}</p>
            </div>
          </div>
        )}

        {/* Primary Focal Section: Upload & Preview */}
        <VideoUploader
          selectedFile={selectedFile}
          previewUrl={previewUrl}
          onFileSelect={handleFileSelect}
          onClearFile={handleClearFile}
          onSubmit={handleSubmit}
          isUploading={isUploading}
          isProcessing={isProcessing}
          videoRef={videoRef}
        />

        {/* Processing Pipeline Section */}
        <ProcessingStatus statusData={statusData} uploadInfo={uploadInfo} />

        {/* Results Section */}
        {resultData && (
          <section className="space-y-8 pt-2">
            <TranscriptPanel
              transcript={resultData.transcript}
              visualObservations={resultData.visual_observations}
              onSeek={handleSeekVideo}
            />
            <RecipeView result={resultData} onSeek={handleSeekVideo} />
          </section>
        )}
      </main>

      <footer className="border-t border-glacier/10 bg-navy/70 py-6 text-center text-xs text-bluegrey">
        Andaaz Se &bull; Built with React, FastAPI, AWS S3, Amazon Transcribe, Amazon Bedrock &amp; Strands Agents
      </footer>
    </div>
  );
}
