import { ChefHat, Eye, Mic, Sparkles, ArrowRight } from 'lucide-react';

export default function LandingHero({ onGetStarted, modeInfo }) {
  return (
    <section className="relative overflow-hidden bg-midnight pt-12 pb-14 sm:pt-16 sm:pb-16">
      {/* Subtle ambient Glacier Blue radial gradients */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-32 left-1/2 -translate-x-1/2 w-[46rem] h-[24rem] rounded-full bg-glacier/12 blur-[110px]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-24 right-0 w-72 h-72 rounded-full bg-ice/5 blur-[90px]"
      />

      <div className="relative max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-navy/90 border border-glacier/20 text-glacier text-xs font-semibold tracking-wide uppercase mb-5 shadow-sm">
            <ChefHat className="w-3.5 h-3.5" />
            <span>Andaaz Se &bull; Multimodal Culinary AI</span>
          </div>

          <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight text-softwhite leading-[1.08]">
            Turn Any Cooking Video Into a{' '}
            <span className="text-glacier">Structured, Beginner-Friendly</span>{' '}
            Recipe
          </h1>

          <p className="mt-5 text-base sm:text-lg text-bluegrey max-w-2xl mx-auto leading-relaxed">
            Home cooks measure by intuition—<em className="text-ice not-italic font-medium">andaaz se</em>—not
            spreadsheets. Andaaz Se fuses speech recognition, computer vision, and Strands
            Agents to capture every spoken tip, physical action, and visual cue.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-4">
            <button
              type="button"
              onClick={onGetStarted}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-7 py-3.5 rounded-xl bg-glacier hover:bg-ice text-midnight font-semibold text-sm sm:text-base shadow-[0_0_28px_rgba(157,217,243,0.22)] hover:shadow-[0_0_36px_rgba(221,243,252,0.32)] transition-all duration-200 hover:-translate-y-0.5"
            >
              <span>Upload Cooking Video</span>
              <ArrowRight className="w-4 h-4" />
            </button>

            {modeInfo && (
              <span className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-medium bg-navy/80 text-ice/90">
                <span className="w-2 h-2 rounded-full bg-glacier animate-pulse" />
                {modeInfo.mode === 'aws'
                  ? `Live AWS Pipeline (${modeInfo.aws_region})`
                  : modeInfo.mode === 'gemini'
                    ? 'Gemini Multimodal Pipeline Active'
                    : 'Local Multimodal Fallback Active'}
              </span>
            )}
          </div>
        </div>

        {/* Aligned 3-column feature cards without heavy outlines */}
        <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-5">
          <div className="group bg-navy/90 hover:bg-navy rounded-2xl p-6 border border-glacier/10 hover:border-glacier/25 shadow-lg shadow-midnight/40 transition-all duration-200 hover:-translate-y-1">
            <div className="w-11 h-11 rounded-xl bg-glacier/15 text-glacier flex items-center justify-center mb-4 group-hover:bg-glacier group-hover:text-midnight transition-colors duration-200">
              <Mic className="w-5 h-5" />
            </div>
            <h3 className="font-display text-base font-semibold text-softwhite">
              Timestamped Speech
            </h3>
            <p className="text-sm text-bluegrey mt-1.5 leading-relaxed">
              Amazon Transcribe or local Whisper captures spoken instructions and exact timing.
            </p>
          </div>

          <div className="group bg-navy/90 hover:bg-navy rounded-2xl p-6 border border-glacier/10 hover:border-glacier/25 shadow-lg shadow-midnight/40 transition-all duration-200 hover:-translate-y-1">
            <div className="w-11 h-11 rounded-xl bg-glacier/15 text-glacier flex items-center justify-center mb-4 group-hover:bg-glacier group-hover:text-midnight transition-colors duration-200">
              <Eye className="w-5 h-5" />
            </div>
            <h3 className="font-display text-base font-semibold text-softwhite">
              Visual Cooking Cues
            </h3>
            <p className="text-sm text-bluegrey mt-1.5 leading-relaxed">
              OpenCV and multimodal vision detect texture, browning, sizzling, and consistency.
            </p>
          </div>

          <div className="group bg-navy/90 hover:bg-navy rounded-2xl p-6 border border-glacier/10 hover:border-glacier/25 shadow-lg shadow-midnight/40 transition-all duration-200 hover:-translate-y-1">
            <div className="w-11 h-11 rounded-xl bg-glacier/15 text-glacier flex items-center justify-center mb-4 group-hover:bg-glacier group-hover:text-midnight transition-colors duration-200">
              <Sparkles className="w-5 h-5" />
            </div>
            <h3 className="font-display text-base font-semibold text-softwhite">
              Honest Uncertainty
            </h3>
            <p className="text-sm text-bluegrey mt-1.5 leading-relaxed">
              Strands Agents synthesize evidence without inventing missing weights or temperatures.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
