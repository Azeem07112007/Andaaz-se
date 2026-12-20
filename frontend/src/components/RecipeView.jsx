import { useEffect, useRef, useState } from 'react';
import { jsPDF } from 'jspdf';
import {
  AlertTriangle,
  BookOpen,
  Check,
  CheckCircle2,
  Clock,
  Download,
  Eye,
  Flame,
  ListChecks,
  ShieldCheck,
  Sparkles,
  Sun,
  Timer,
} from 'lucide-react';

function parseTimestampSeconds(ts) {
  if (!ts) return 0;
  const first = ts.split('-')[0].trim();
  const parts = first.split(':').map((n) => parseInt(n, 10));
  if (parts.some(Number.isNaN)) return 0;
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return 0;
}

function isProviderModeNotice(noticeText) {
  if (!noticeText) return false;
  const upper = noticeText.toUpperCase();
  return upper.startsWith('GEMINI MODE:') || upper.startsWith('LOCAL MODE:');
}

export default function RecipeView({ result, onSeek }) {
  const [checkedIngredients, setCheckedIngredients] = useState({});
  const [completedSteps, setCompletedSteps] = useState({});
  const [keepAwake, setKeepAwake] = useState(false);
  const wakeLockRef = useRef(null);
  const hasPersonalized = Boolean(result?.personalized?.adapted_recipe);
  const [activeView, setActiveView] = useState(hasPersonalized ? 'personalized' : 'original');

  useEffect(() => {
    setActiveView(result?.personalized?.adapted_recipe ? 'personalized' : 'original');
    setCheckedIngredients({});
    setCompletedSteps({});
  }, [result?.personalized]);

  useEffect(() => {
    return () => {
      wakeLockRef.current?.release?.().catch(() => {});
    };
  }, []);

  const toggleKeepAwake = async () => {
    if (keepAwake) {
      await wakeLockRef.current?.release?.().catch(() => {});
      wakeLockRef.current = null;
      setKeepAwake(false);
      return;
    }
    try {
      if ('wakeLock' in navigator) {
        wakeLockRef.current = await navigator.wakeLock.request('screen');
        wakeLockRef.current.addEventListener?.('release', () => setKeepAwake(false));
        setKeepAwake(true);
      } else {
        setKeepAwake(true);
      }
    } catch {
      setKeepAwake(false);
    }
  };

  if (!result?.recipe) return null;

  const { recipe: originalRecipe, personalized, notice } = result;
  const showingPersonalized = activeView === 'personalized' && hasPersonalized;
  const activeRecipe = showingPersonalized ? personalized.adapted_recipe : originalRecipe;
  const showNotice = notice && !isProviderModeNotice(notice);

  const toggleIngredient = (idx) => {
    const key = `${activeView}-${idx}`;
    setCheckedIngredients((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const toggleStepDone = (stepNum) => {
    const key = `${activeView}-step-${stepNum}`;
    setCompletedSteps((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleDownloadPdf = () => {
    const doc = new jsPDF({ unit: 'pt', format: 'a4' });
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const margin = 48;
    const maxWidth = pageWidth - margin * 2;
    let y = 52;

    const ensureSpace = (needed = 24) => {
      if (y + needed > pageHeight - margin) {
        doc.addPage();
        y = 52;
      }
    };

    const writeWrapped = (text, { size = 10.5, bold = false, color = [73, 56, 46], indent = 0, gap = 6 } = {}) => {
      if (!text) return;
      doc.setFont('helvetica', bold ? 'bold' : 'normal');
      doc.setFontSize(size);
      doc.setTextColor(...color);
      const lines = doc.splitTextToSize(String(text), maxWidth - indent);
      const lineHeight = size * 1.42;
      for (const line of lines) {
        ensureSpace(lineHeight);
        doc.text(line, margin + indent, y);
        y += lineHeight;
      }
      y += gap;
    };

    // Brand label
    writeWrapped(
      showingPersonalized ? 'ANDAAZ SE  •  PERSONALIZED RECIPE' : 'ANDAAZ SE  •  RECIPE',
      { size: 9, bold: true, color: [182, 95, 53], gap: 4 }
    );

    // Title
    writeWrapped(activeRecipe.recipe_name || 'Untitled Recipe', {
      size: 20,
      bold: true,
      color: [73, 56, 46],
      gap: 6,
    });

    // Description
    if (activeRecipe.description) {
      writeWrapped(activeRecipe.description, { size: 10.5, color: [129, 118, 109], gap: 10 });
    }

    // Divider
    ensureSpace(12);
    doc.setDrawColor(232, 225, 213);
    doc.line(margin, y, pageWidth - margin, y);
    y += 16;

    // Times & Personalization Summary
    writeWrapped(
      `Preparation Time: ${activeRecipe.preparation_time || 'Unknown from video'}   |   Cooking Time: ${activeRecipe.cooking_time || 'Unknown from video'}`,
      { size: 10, bold: true, color: [73, 56, 46], gap: 8 }
    );

    if (showingPersonalized && personalized?.preferences) {
      const p = personalized.preferences;
      writeWrapped(
        `Tailored For: ${p.servings} ${p.servings === 1 ? 'Serving' : 'Servings'} • ${p.spice_level} Spice • ${p.oil_preference} Oil • ${p.salt_preference} Salt • ${p.taste_preference} Taste • ${p.dietary_preference}`,
        { size: 9.5, color: [113, 132, 93], bold: true, gap: 10 }
      );
    }

    // What Changed (if personalized)
    if (showingPersonalized && personalized?.changes_summary?.length > 0) {
      ensureSpace(30);
      writeWrapped('What Changed From Original', { size: 12.5, bold: true, color: [182, 95, 53], gap: 6 });
      for (const chg of personalized.changes_summary) {
        writeWrapped(`• ${chg.title}${chg.detail ? `: ${chg.detail}` : ''}`, {
          size: 9.5,
          color: [73, 56, 46],
          indent: 8,
          gap: 3,
        });
      }
      y += 8;
    }

    // Ingredients
    ensureSpace(30);
    writeWrapped(`Ingredients (${activeRecipe.ingredients?.length || 0})`, {
      size: 13,
      bold: true,
      color: [73, 56, 46],
      gap: 6,
    });
    for (const item of activeRecipe.ingredients || []) {
      writeWrapped(`• ${item}`, { size: 10, color: [73, 56, 46], indent: 8, gap: 3 });
    }
    y += 10;

    // Instructions
    ensureSpace(30);
    writeWrapped('Step-by-Step Instructions', {
      size: 13,
      bold: true,
      color: [73, 56, 46],
      gap: 8,
    });
    for (const step of activeRecipe.instructions || []) {
      const tsLabel = step.timestamp ? ` [${step.timestamp}]` : '';
      writeWrapped(`${step.step}.${tsLabel} ${step.instruction}`, {
        size: 10.5,
        bold: true,
        color: [73, 56, 46],
        gap: 3,
      });
      if (step.visual_cue) {
        writeWrapped(`Visual Cue: ${step.visual_cue}`, {
          size: 9.5,
          color: [113, 132, 93],
          indent: 14,
          gap: 3,
        });
      }
      y += 4;
    }

    // Uncertain / Estimated Details
    if (activeRecipe.uncertain_details?.length > 0) {
      y += 6;
      ensureSpace(30);
      writeWrapped('Uncertain or Estimated Details', {
        size: 12,
        bold: true,
        color: [182, 95, 53],
        gap: 6,
      });
      for (const detail of activeRecipe.uncertain_details) {
        writeWrapped(`• ${detail}`, { size: 9.5, color: [129, 118, 109], indent: 8, gap: 3 });
      }
    }

    const suffix = showingPersonalized ? '-personalized' : '';
    const filename = `${(activeRecipe.recipe_name || 'andaaz-se-recipe').toLowerCase().replace(/[^a-z0-9]+/g, '-')}${suffix}.pdf`;
    doc.save(filename);
  };

  return (
    <div className="space-y-6">
      {showNotice && (
        <div className="rounded-2xl bg-terracotta-light/80 p-4 flex items-start gap-3 border border-terracotta/30 shadow-sm">
          <AlertTriangle className="w-5 h-5 text-terracotta shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-bold text-espresso">Processing Notice</p>
            <p className="mt-0.5 text-warmgrey leading-relaxed">{notice}</p>
          </div>
        </div>
      )}

      {/* Digital Cookbook Card */}
      <article className="bg-white rounded-3xl border border-borderwarm p-6 sm:p-10 shadow-card">
        {/* Original vs Personalized View Switcher */}
        {hasPersonalized && (
          <div className="mb-7 pb-6 border-b border-borderwarm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="inline-flex rounded-2xl bg-sand p-1.5 border border-borderwarm self-start">
              <button
                type="button"
                onClick={() => setActiveView('original')}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold transition-all duration-200 ${
                  activeView === 'original'
                    ? 'bg-white text-espresso shadow-sm'
                    : 'text-warmgrey hover:text-espresso'
                }`}
              >
                <BookOpen className="w-4 h-4" />
                Original Recipe
              </button>
              <button
                type="button"
                onClick={() => setActiveView('personalized')}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold transition-all duration-200 ${
                  activeView === 'personalized'
                    ? 'bg-terracotta text-white shadow-sm'
                    : 'text-warmgrey hover:text-espresso'
                }`}
              >
                <Sparkles className="w-4 h-4" />
                My Personalized Recipe
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="px-3 py-1 rounded-full bg-sage-light text-sage-dark font-semibold border border-sage/20">
                {personalized.preferences.servings}{' '}
                {personalized.preferences.servings === 1 ? 'Serving' : 'Servings'}
              </span>
              <span className="px-3 py-1 rounded-full bg-terracotta-light text-terracotta-dark font-semibold border border-terracotta/20">
                {personalized.preferences.spice_level} Spice
              </span>
              {personalized.preferences.dietary_preference !== 'No Restriction' && (
                <span className="px-3 py-1 rounded-full bg-sage-light text-sage-dark font-semibold border border-sage/20">
                  {personalized.preferences.dietary_preference}
                </span>
              )}
            </div>
          </div>
        )}

        {/* Cookbook Header */}
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-5 pb-7 border-b border-borderwarm">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-terracotta mb-2.5">
              {showingPersonalized ? (
                <>
                  <Sparkles className="w-4 h-4" />
                  <span>Cook It Your Way &bull; Personalized Edition</span>
                </>
              ) : (
                <>
                  <BookOpen className="w-4 h-4" />
                  <span>Digital Cookbook &bull; Original Video Recipe</span>
                </>
              )}
            </div>
            <h2 className="font-display text-3xl sm:text-4xl font-bold text-espresso leading-tight">
              {activeRecipe.recipe_name}
            </h2>
            <p className="mt-3 text-warmgrey text-sm sm:text-base leading-relaxed max-w-2xl">
              {activeRecipe.description}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0 self-start">
            <button
              type="button"
              onClick={toggleKeepAwake}
              title="Keep your phone screen awake while cooking"
              className={`inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border text-xs font-semibold transition-all duration-200 shadow-sm ${
                keepAwake
                  ? 'bg-sage text-white border-sage'
                  : 'bg-cream hover:bg-sand text-espresso border-borderwarm'
              }`}
            >
              <Sun className="w-4 h-4" />
              <span>{keepAwake ? 'Screen Awake On' : 'Keep Screen Awake'}</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadPdf}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-cream hover:bg-terracotta text-espresso hover:text-white border border-borderwarm hover:border-terracotta text-xs font-semibold transition-all duration-200 shadow-sm"
            >
              <Download className="w-4 h-4" />
              Download PDF
            </button>
          </div>
        </div>

        {/* Adaptation Highlights & Validation (Personalized View Only) */}
        {showingPersonalized && (
          <div className="py-6 border-b border-borderwarm grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* What Changed */}
            <div className="lg:col-span-7 rounded-2xl bg-terracotta-light/55 border border-terracotta/25 p-5">
              <div className="flex items-center justify-between gap-2 mb-3">
                <h3 className="font-display text-base font-bold text-espresso flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-terracotta" />
                  What Changed From Original
                </h3>
                <span className="text-[11px] font-medium text-warmgrey">
                  Base: {personalized.base_servings_assumed}
                </span>
              </div>

              {personalized.changes_summary?.length > 0 ? (
                <ul className="space-y-2.5">
                  {personalized.changes_summary.map((chg, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-2.5 bg-white/85 rounded-xl px-3.5 py-2.5 border border-terracotta/15 text-xs sm:text-sm"
                    >
                      <span className="px-2 py-0.5 rounded-md bg-terracotta-light text-terracotta-dark font-semibold uppercase text-[10px] tracking-wide shrink-0 mt-0.5">
                        {chg.category}
                      </span>
                      <div>
                        <p className="font-semibold text-espresso">{chg.title}</p>
                        {chg.detail && (
                          <p className="text-warmgrey mt-0.5 leading-relaxed">{chg.detail}</p>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs sm:text-sm text-warmgrey">
                  Adapted to match your selected servings and flavor profile.
                </p>
              )}
            </div>

            {/* Validation Report */}
            <div className="lg:col-span-5 rounded-2xl bg-sage-light/70 border border-sage/25 p-5">
              <h3 className="font-display text-base font-bold text-espresso flex items-center gap-2 mb-3">
                <ShieldCheck className="w-4 h-4 text-sage-dark" />
                Recipe Validation
                <span
                  className={`ml-auto px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${
                    personalized.validation?.passed
                      ? 'bg-white text-sage-dark border-sage/30'
                      : 'bg-terracotta-light text-terracotta-dark border-terracotta/30'
                  }`}
                >
                  {personalized.validation?.passed ? 'Verified' : 'Needs Review'}
                </span>
              </h3>

              <ul className="space-y-2 text-xs text-espresso">
                {personalized.validation?.checks?.map((chk, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-sage-dark shrink-0 mt-0.5" />
                    <span className="leading-relaxed">{chk}</span>
                  </li>
                ))}
              </ul>

              {personalized.validation?.warnings?.length > 0 && (
                <div className="mt-3 pt-3 border-t border-sage/20 space-y-1.5">
                  {personalized.validation.warnings.map((warn, idx) => (
                    <p key={idx} className="text-xs text-terracotta-dark flex items-start gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      <span>{warn}</span>
                    </p>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Prep & Cook Time Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 py-6 border-b border-borderwarm">
          <div className="flex items-center gap-3.5 rounded-2xl bg-cream border border-borderwarm p-4">
            <div className="w-10 h-10 rounded-xl bg-sage-light text-sage-dark flex items-center justify-center shrink-0">
              <Timer className="w-5 h-5" />
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-warmgrey">
                Preparation Time
              </p>
              <p className="text-sm sm:text-base font-semibold text-espresso mt-0.5">
                {activeRecipe.preparation_time || 'Unknown from video'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3.5 rounded-2xl bg-cream border border-borderwarm p-4">
            <div className="w-10 h-10 rounded-xl bg-terracotta-light text-terracotta flex items-center justify-center shrink-0">
              <Flame className="w-5 h-5" />
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-warmgrey">
                Cooking Time
              </p>
              <p className="text-sm sm:text-base font-semibold text-espresso mt-0.5">
                {activeRecipe.cooking_time || 'Unknown from video'}
              </p>
            </div>
          </div>
        </div>

        {/* Ingredients Checklist + Numbered Instructions */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 pt-7">
          {/* Ingredients Checklist */}
          <div className="lg:col-span-4">
            <div className="bg-cream rounded-2xl border border-borderwarm p-5">
              <h3 className="font-display text-lg font-bold text-espresso flex items-center gap-2 mb-4">
                <ListChecks className="w-5 h-5 text-terracotta" />
                Ingredients ({activeRecipe.ingredients?.length || 0})
              </h3>
              <ul className="space-y-2.5">
                {activeRecipe.ingredients?.map((item, idx) => {
                  const checked = !!checkedIngredients[`${activeView}-${idx}`];
                  return (
                    <li key={idx}>
                      <button
                        type="button"
                        onClick={() => toggleIngredient(idx)}
                        className={`w-full text-left flex items-start gap-3 rounded-xl px-3.5 py-2.5 text-sm border transition-all duration-150 ${
                          checked
                            ? 'bg-sage-light/60 border-sage/25 text-warmgrey line-through'
                            : 'bg-white border-borderwarm text-espresso hover:border-terracotta/40'
                        }`}
                      >
                        <span
                          className={`mt-0.5 w-4 h-4 rounded flex items-center justify-center shrink-0 border transition-colors ${
                            checked
                              ? 'bg-sage border-sage text-white'
                              : 'border-warmgrey/40 bg-cream'
                          }`}
                        >
                          {checked && <Check className="w-3 h-3" />}
                        </span>
                        <span className="leading-snug">{item}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          </div>

          {/* Numbered Instructions */}
          <div className="lg:col-span-8">
            <h3 className="font-display text-lg font-bold text-espresso mb-4">
              Step-by-Step Instructions
            </h3>
            <ol className="space-y-4">
              {activeRecipe.instructions?.map((step) => {
                const isDone = !!completedSteps[`${activeView}-step-${step.step}`];
                return (
                <li
                  key={step.step}
                  className={`rounded-2xl p-5 sm:p-6 border transition-colors duration-200 ${
                    isDone
                      ? 'bg-sage-light/45 border-sage/30'
                      : 'bg-cream border-borderwarm hover:border-terracotta/30'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2.5 mb-3">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span
                        className={`w-8 h-8 rounded-full text-white text-xs font-bold flex items-center justify-center shadow-sm ${
                          isDone ? 'bg-sage' : 'bg-terracotta'
                        }`}
                      >
                        {isDone ? <Check className="w-4 h-4" /> : step.step}
                      </span>
                      {step.timestamp && (
                        <button
                          type="button"
                          onClick={() => onSeek?.(parseTimestampSeconds(step.timestamp))}
                          title="Jump video to timestamp"
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-terracotta-light text-terracotta hover:bg-terracotta hover:text-white text-xs font-mono font-semibold transition-colors border border-terracotta/20"
                        >
                          <Clock className="w-3 h-3" />
                          {step.timestamp}
                        </button>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() => toggleStepDone(step.step)}
                      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border transition-colors ${
                        isDone
                          ? 'bg-sage text-white border-sage'
                          : 'bg-white text-warmgrey border-borderwarm hover:border-sage/50 hover:text-espresso'
                      }`}
                    >
                      <Check className="w-3.5 h-3.5" />
                      <span>{isDone ? 'Done' : 'Mark Done'}</span>
                    </button>
                  </div>

                  <p
                    className={`text-sm sm:text-base font-medium leading-relaxed ${
                      isDone ? 'text-warmgrey line-through' : 'text-espresso'
                    }`}
                  >
                    {step.instruction}
                  </p>

                  {step.visual_cue && (
                    <div className="mt-4 rounded-xl bg-sage-light/70 border border-sage/25 p-3.5 flex items-start gap-2.5">
                      <Eye className="w-4 h-4 text-sage-dark shrink-0 mt-0.5" />
                      <p className="text-xs sm:text-sm text-espresso leading-relaxed">
                        <span className="font-semibold text-sage-dark">Visual Cue: </span>
                        {step.visual_cue}
                      </p>
                    </div>
                  )}

                  {step.ingredients_used?.length > 0 && (
                    <div className="mt-3.5 flex flex-wrap gap-1.5">
                      {step.ingredients_used.map((ing, i) => (
                        <span
                          key={i}
                          className="px-2.5 py-0.5 rounded-full bg-white border border-borderwarm text-warmgrey text-xs font-medium"
                        >
                          {ing}
                        </span>
                      ))}
                    </div>
                  )}
                </li>
                );
              })}
            </ol>
          </div>
        </div>

        {/* Uncertain Details Panel */}
        {activeRecipe.uncertain_details?.length > 0 && (
          <div className="mt-8 rounded-2xl bg-terracotta-light/60 border border-terracotta/25 p-5 sm:p-6">
            <h3 className="font-display text-base font-bold text-espresso flex items-center gap-2 mb-2.5">
              <AlertTriangle className="w-4 h-4 text-terracotta" />
              Uncertain or Estimated Details
            </h3>
            <ul className="list-disc list-inside space-y-1.5 text-sm text-warmgrey">
              {activeRecipe.uncertain_details.map((detail, idx) => (
                <li key={idx}>{detail}</li>
              ))}
            </ul>
          </div>
        )}
      </article>
    </div>
  );
}
