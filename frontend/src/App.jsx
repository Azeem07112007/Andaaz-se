import { useEffect, useRef, useState } from 'react';
import { AlertCircle, ChefHat, Upload } from 'lucide-react';
import {
  fetchHealth,
  fetchPreferences,
  getProcessingStatus,
  getRecipeResult,
  getVideoPreviewUrl,
  personalizeRecipe,
  saveDefaultPreferences,
  startProcessing,
  uploadVideo,
  uploadYouTubeUrl,
} from './api/client';
import LandingHero from './components/LandingHero';
import VideoUploader from './components/VideoUploader';
import PreferencesPanel from './components/PreferencesPanel';
import ProcessingStatus from './components/ProcessingStatus';
import TranscriptPanel from './components/TranscriptPanel';
import RecipeView from './components/RecipeView';

const DEFAULT_PREFERENCES = {
  servings: 2,
  spice_level: 'Medium',
  oil_preference: 'Normal',
  salt_preference: 'Normal',
  taste_preference: 'Balanced',
  dietary_preference: 'No Restriction',
  additional_instructions: '',
};

export default function App() {
  const workspaceRef = useRef(null);
  const videoRef = useRef(null);

  const [modeInfo, setModeInfo] = useState(null);
  const [preferences, setPreferences] = useState(DEFAULT_PREFERENCES);
  const [isSavingDefault, setIsSavingDefault] = useState(false);
  const [defaultSavedMsg, setDefaultSavedMsg] = useState('');
  const [isPersonalizing, setIsPersonalizing] = useState(false);

  const [inputMode, setInputMode] = useState('youtube');
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [language, setLanguage] = useState('auto');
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

    fetchPreferences()
      .then((saved) => {
        if (saved) setPreferences(saved);
      })
      .catch(() => {
        // Use defaults if preferences endpoint is unavailable
      });
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith('blob:')) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFileSelect = (file) => {
    setErrorMsg('');
    setUploadInfo(null);
    setStatusData(null);
    setResultData(null);
    if (previewUrl && previewUrl.startsWith('blob:')) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleClearFile = () => {
    if (previewUrl && previewUrl.startsWith('blob:')) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setYoutubeUrl('');
    setPreviewUrl('');
    setUploadInfo(null);
    setStatusData(null);
    setResultData(null);
    setErrorMsg('');
  };

  const handleInputModeChange = (nextMode) => {
    if (nextMode === inputMode) return;
    handleClearFile();
    setInputMode(nextMode);
  };

  const handleSeekVideo = (seconds) => {
    if (videoRef.current && typeof seconds === 'number' && !Number.isNaN(seconds)) {
      videoRef.current.currentTime = seconds;
      videoRef.current.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      videoRef.current.play().catch(() => {});
    }
  };

  const scrollToWorkspace = () => {
    workspaceRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSaveDefaultPreferences = async () => {
    setIsSavingDefault(true);
    setDefaultSavedMsg('');
    try {
      const saved = await saveDefaultPreferences(preferences);
      setPreferences(saved);
      setDefaultSavedMsg('Default cooking profile saved.');
      setTimeout(() => setDefaultSavedMsg(''), 3500);
    } catch (err) {
      setErrorMsg(err.message || 'Could not save default preferences.');
    } finally {
      setIsSavingDefault(false);
    }
  };

  const handlePersonalizeExisting = async () => {
    if (!resultData?.video_id) return;
    setErrorMsg('');
    setIsPersonalizing(true);
    try {
      const personalized = await personalizeRecipe(resultData.video_id, preferences, false);
      setResultData((prev) => (prev ? { ...prev, personalized } : prev));
    } catch (err) {
      setErrorMsg(err.message || 'Failed to personalize recipe.');
    } finally {
      setIsPersonalizing(false);
    }
  };

  const handleSubmit = async () => {
    if (inputMode === 'file' && !selectedFile) return;
    if (inputMode === 'youtube' && !youtubeUrl.trim()) return;
    setErrorMsg('');
    setResultData(null);
    setIsUploading(true);

    try {
      const uploaded =
        inputMode === 'youtube'
          ? await uploadYouTubeUrl(youtubeUrl.trim())
          : await uploadVideo(selectedFile);
      setUploadInfo(uploaded);
      if (inputMode === 'youtube') {
        setPreviewUrl(getVideoPreviewUrl(uploaded.video_id));
      }
      setIsUploading(false);
      setIsProcessing(true);

      await startProcessing(uploaded.video_id, preferences, false, language);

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
    <div className="min-h-screen flex flex-col bg-cream text-espresso">
      {/* Clean Warm Navigation Bar */}
      <header className="sticky top-0 z-30 bg-white/90 backdrop-blur-md border-b border-borderwarm">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-terracotta text-white flex items-center justify-center shadow-sm">
              <ChefHat className="w-5 h-5" />
            </div>
            <div>
              <span className="font-display font-bold text-lg tracking-tight text-espresso">
                Andaaz Se
              </span>
              <span className="hidden md:inline-block ml-2.5 text-xs text-warmgrey border-l border-borderwarm pl-2.5">
                Multimodal Culinary AI
              </span>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-warmgrey">
            <a href="#features" className="hover:text-terracotta transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-terracotta transition-colors">
              How It Works
            </a>
            <button
              type="button"
              onClick={scrollToWorkspace}
              className="hover:text-terracotta transition-colors"
            >
              Workspace
            </button>
          </nav>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={scrollToWorkspace}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-terracotta hover:bg-terracotta-dark text-white text-xs sm:text-sm font-semibold shadow-sm transition-all duration-200"
            >
              <Upload className="w-3.5 h-3.5" />
              <span>Upload Video</span>
            </button>
          </div>
        </div>
      </header>

      <LandingHero modeInfo={modeInfo} onGetStarted={scrollToWorkspace} />

      <main
        ref={workspaceRef}
        className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 lg:px-8 pb-20 pt-6 space-y-8"
      >
        {errorMsg && (
          <div className="rounded-2xl bg-terracotta-light p-4 flex items-start gap-3 text-sm border border-terracotta/30 shadow-sm">
            <AlertCircle className="w-5 h-5 text-terracotta shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold text-espresso">Processing Error</p>
              <p className="text-warmgrey mt-0.5 leading-relaxed">{errorMsg}</p>
            </div>
          </div>
        )}

        {/* Primary Focal Section: Upload & Preview */}
        <VideoUploader
          inputMode={inputMode}
          onInputModeChange={handleInputModeChange}
          selectedFile={selectedFile}
          youtubeUrl={youtubeUrl}
          onYouTubeUrlChange={setYoutubeUrl}
          previewUrl={previewUrl}
          onFileSelect={handleFileSelect}
          onClearFile={handleClearFile}
          onSubmit={handleSubmit}
          isUploading={isUploading}
          isProcessing={isProcessing}
          videoRef={videoRef}
          language={language}
          onLanguageChange={setLanguage}
        />

        {/* Cook It Your Way: Personalization Preferences */}
        <PreferencesPanel
          preferences={preferences}
          onChange={setPreferences}
          onSaveDefault={handleSaveDefaultPreferences}
          isSavingDefault={isSavingDefault}
          defaultSavedMsg={defaultSavedMsg}
          hasResult={Boolean(resultData?.recipe)}
          onPersonalizeNow={handlePersonalizeExisting}
          isPersonalizing={isPersonalizing}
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

      <footer className="border-t border-borderwarm bg-sand/60 py-7 px-4">
        <div className="max-w-6xl mx-auto flex items-center justify-center text-xs text-warmgrey">
          <div className="flex items-center gap-2 font-medium text-espresso">
            <ChefHat className="w-4 h-4 text-terracotta" />
            <span>Andaaz Se</span>
            <span className="text-warmgrey font-normal">&bull; Multimodal Culinary AI</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
