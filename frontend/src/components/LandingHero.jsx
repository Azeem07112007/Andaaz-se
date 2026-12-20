import { ArrowRight, ChefHat, Eye, Mic, Sparkles, UtensilsCrossed } from 'lucide-react';

const FEATURES = [
  {
    icon: Mic,
    title: 'Timestamped Speech Recognition',
    description:
      'Captures spoken instructions, culinary tips, and exact timestamps from Amazon Transcribe or local Whisper.',
    accent: 'bg-terracotta-light text-terracotta',
  },
  {
    icon: Eye,
    title: 'Visual Cooking Analysis',
    description:
      'Reads physical cooking actions, sizzling textures, browning, and visible ingredients from sampled video frames.',
    accent: 'bg-sage-light text-sage-dark',
  },
  {
    icon: Sparkles,
    title: 'AI-Powered Recipe Generation',
    description:
      'Synthesizes speech and vision into structured recipes—explicitly flagging uncertain quantities without guessing.',
    accent: 'bg-terracotta-light text-terracotta',
  },
];

const HOW_IT_WORKS = [
  {
    step: '01',
    title: 'Prep & Ingredients',
    description: 'Extracts audio tracks and samples key cooking frames from your demonstration video.',
    image: '/images/prep-ingredients.jpg',
    alt: 'Fresh cooking preparation with chopped vegetables and whole spices on a wooden board',
  },
  {
    step: '02',
    title: 'Spices & Technique',
    description: 'Tracks tempering, stirring, colour shifts, and spoken measurements in real time.',
    image: '/images/spices-cooking.jpg',
    alt: 'Aromatic spices and curry leaves tempering in a warm skillet',
  },
  {
    step: '03',
    title: 'Cookbook-Ready Dish',
    description: 'Delivers a verified digital recipe with clickable timestamps, cues, and JSON export.',
    image: '/images/finished-dish.jpg',
    alt: 'Finished Indian curry dish garnished with fresh cilantro in a ceramic bowl',
  },
];

export default function LandingHero({ onGetStarted, modeInfo }) {
  return (
    <section className="relative overflow-hidden bg-cream pt-10 pb-14 sm:pt-14 sm:pb-16">
      {/* Subtle warm editorial background accents */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-28 -left-24 w-[28rem] h-[28rem] rounded-full bg-terracotta/10 blur-[110px]"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-16 -right-24 w-[26rem] h-[26rem] rounded-full bg-sage/12 blur-[110px]"
      />

      <div className="relative max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Split-layout Hero */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left Column: Headline, Description, CTA */}
          <div className="lg:col-span-6 text-left">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-borderwarm text-terracotta text-xs font-semibold tracking-wide uppercase shadow-sm mb-5">
              <ChefHat className="w-3.5 h-3.5" />
              <span>Andaaz Se &bull; Multimodal Culinary AI</span>
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-[3.35rem] font-bold tracking-tight text-espresso leading-[1.1]">
              Turn Any Cooking Video Into a{' '}
              <span className="text-terracotta italic font-semibold">
                Structured, Beginner-Friendly
              </span>{' '}
              Recipe
            </h1>

            <p className="mt-5 text-base sm:text-lg text-warmgrey leading-relaxed max-w-xl">
              Home cooks measure by intuition—<em className="text-espresso font-medium">andaaz se</em>—not
              spreadsheets. Andaaz Se fuses speech recognition, multimodal frame vision, and
              Strands Agents to capture every spoken tip, physical action, and visual cue.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={onGetStarted}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-7 py-3.5 rounded-xl bg-terracotta hover:bg-terracotta-dark text-white font-semibold text-sm sm:text-base shadow-md shadow-terracotta/20 hover:shadow-lg hover:shadow-terracotta/25 transition-all duration-200 hover:-translate-y-0.5"
              >
                <span>Upload Cooking Video</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Right Column: Curated Culinary Photograph */}
          <div className="lg:col-span-6">
            <div className="relative rounded-3xl overflow-hidden bg-white p-2.5 shadow-card border border-borderwarm">
              <div className="relative rounded-2xl overflow-hidden aspect-[4/3]">
                <img
                  src="/images/hero-indian-cuisine.jpg"
                  alt="Beautifully presented Indian curry, saffron basmati rice, garlic naan, and whole spices"
                  className="w-full h-full object-cover"
                />
                <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-espresso/45 via-transparent to-transparent" />
              </div>

              <div className="mt-2.5 px-3 py-2 flex items-center justify-between gap-3 text-xs">
                <div className="flex items-center gap-2 text-espresso font-medium">
                  <span className="w-7 h-7 rounded-lg bg-terracotta-light text-terracotta flex items-center justify-center">
                    <UtensilsCrossed className="w-3.5 h-3.5" />
                  </span>
                  <span>From kitchen intuition to structured cookbook</span>
                </div>
                <span className="hidden sm:inline-block text-warmgrey font-medium">
                  Speech + Vision AI
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Three Feature Cards */}
        <div id="features" className="mt-14 grid grid-cols-1 md:grid-cols-3 gap-6">
          {FEATURES.map((feature) => {
            const Icon = feature.icon;
            return (
              <div
                key={feature.title}
                className="group bg-white rounded-2xl p-6 border border-borderwarm shadow-card hover:shadow-card-hover transition-all duration-200 hover:-translate-y-1"
              >
                <div
                  className={`w-11 h-11 rounded-xl ${feature.accent} flex items-center justify-center mb-4 transition-transform duration-200 group-hover:scale-105`}
                >
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-display text-lg font-semibold text-espresso">
                  {feature.title}
                </h3>
                <p className="text-sm text-warmgrey mt-2 leading-relaxed">
                  {feature.description}
                </p>
              </div>
            );
          })}
        </div>

        {/* How It Works Visual Showcase */}
        <div id="how-it-works" className="mt-14 pt-12 border-t border-borderwarm">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-7">
            <div>
              <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta">
                How It Works
              </span>
              <h2 className="font-display text-2xl sm:text-3xl font-bold text-espresso mt-1">
                From Preparation to Plated Recipe
              </h2>
            </div>
            <p className="text-sm text-warmgrey max-w-md">
              Every uploaded demonstration is analyzed frame by frame and word by word—never
              from static templates.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {HOW_IT_WORKS.map((item) => (
              <div
                key={item.step}
                className="bg-white rounded-2xl overflow-hidden border border-borderwarm shadow-card hover:shadow-card-hover transition-all duration-200"
              >
                <div className="relative h-44 overflow-hidden bg-sand">
                  <img
                    src={item.image}
                    alt={item.alt}
                    className="w-full h-full object-cover transition-transform duration-500 hover:scale-105"
                  />
                  <span className="absolute top-3 left-3 px-2.5 py-1 rounded-full bg-white/95 text-espresso font-mono text-xs font-semibold shadow-sm border border-borderwarm">
                    Step {item.step}
                  </span>
                </div>
                <div className="p-5">
                  <h3 className="font-display text-base font-semibold text-espresso">
                    {item.title}
                  </h3>
                  <p className="text-sm text-warmgrey mt-1.5 leading-relaxed">
                    {item.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
