import { AlertTriangle, Clock, Download, Eye, ListChecks, Utensils } from 'lucide-react';

const CONFIDENCE_STYLES = {
  high: 'bg-glacier/20 text-ice',
  medium: 'bg-navy text-glacier',
  low: 'bg-navy text-bluegrey',
};

function parseTimestampSeconds(ts) {
  if (!ts) return 0;
  const first = ts.split('-')[0].trim();
  const parts = first.split(':').map((n) => parseInt(n, 10));
  if (parts.some(Number.isNaN)) return 0;
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return 0;
}

export default function RecipeView({ result, onSeek }) {
  if (!result?.recipe) return null;

  const { recipe, notice } = result;

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(recipe, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(recipe.recipe_name || 'andaaz-se-recipe').toLowerCase().replace(/[^a-z0-9]+/g, '-')}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {notice && (
        <div className="rounded-2xl bg-navy p-4 flex items-start gap-3 text-ice border border-glacier/20">
          <AlertTriangle className="w-5 h-5 text-glacier shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-bold text-softwhite">Processing Notice</p>
            <p className="mt-0.5 text-bluegrey">{notice}</p>
          </div>
        </div>
      )}

      <div className="bg-navy rounded-3xl border border-glacier/15 p-6 sm:p-8 shadow-2xl shadow-midnight/60">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-6 border-b border-glacier/10">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-glacier mb-2">
              <Utensils className="w-4 h-4" />
              <span>Generated Structured Recipe</span>
            </div>
            <h2 className="font-display text-2xl sm:text-3xl font-bold text-softwhite">
              {recipe.recipe_name}
            </h2>
            <p className="mt-2 text-bluegrey text-sm sm:text-base leading-relaxed max-w-2xl">
              {recipe.description}
            </p>
          </div>

          <button
            type="button"
            onClick={handleDownloadJson}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-glacier/15 hover:bg-glacier text-glacier hover:text-midnight text-xs font-semibold shrink-0 self-start transition-all duration-200"
          >
            <Download className="w-4 h-4" />
            Export JSON
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 py-5 border-b border-glacier/10">
          <div className="rounded-2xl bg-midnight/75 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-bluegrey">
              Preparation Time
            </p>
            <p className="text-sm font-semibold text-softwhite mt-1">
              {recipe.preparation_time || 'Unknown from video'}
            </p>
          </div>
          <div className="rounded-2xl bg-midnight/75 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-bluegrey">
              Cooking Time
            </p>
            <p className="text-sm font-semibold text-softwhite mt-1">
              {recipe.cooking_time || 'Unknown from video'}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 pt-6">
          <div className="lg:col-span-1">
            <h3 className="font-display text-base font-bold text-softwhite flex items-center gap-2 mb-3.5">
              <ListChecks className="w-4 h-4 text-glacier" />
              Ingredients ({recipe.ingredients?.length || 0})
            </h3>
            <ul className="space-y-2">
              {recipe.ingredients?.map((item, idx) => (
                <li
                  key={idx}
                  className="text-sm text-softwhite bg-midnight/70 rounded-xl px-4 py-2.5 hover:bg-midnight transition-colors"
                >
                  {item}
                </li>
              ))}
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h3 className="font-display text-base font-bold text-softwhite mb-3.5">
              Step-by-Step Instructions
            </h3>
            <ol className="space-y-4">
              {recipe.instructions?.map((step) => {
                const confKey = (step.confidence || 'medium').toLowerCase();
                const confClass = CONFIDENCE_STYLES[confKey] || CONFIDENCE_STYLES.medium;

                return (
                  <li
                    key={step.step}
                    className="rounded-2xl p-5 bg-midnight/75 hover:bg-midnight transition-colors duration-200"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                      <div className="flex items-center gap-2.5">
                        <span className="w-7 h-7 rounded-full bg-glacier text-midnight text-xs font-bold flex items-center justify-center">
                          {step.step}
                        </span>
                        {step.timestamp && (
                          <button
                            type="button"
                            onClick={() => onSeek?.(parseTimestampSeconds(step.timestamp))}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-glacier/15 text-glacier hover:bg-glacier hover:text-midnight text-xs font-mono font-semibold transition-colors"
                          >
                            <Clock className="w-3 h-3" />
                            {step.timestamp}
                          </button>
                        )}
                      </div>

                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${confClass}`}
                      >
                        {confKey} confidence
                      </span>
                    </div>

                    <p className="text-sm sm:text-base text-softwhite font-medium leading-relaxed">
                      {step.instruction}
                    </p>

                    {step.visual_cue && (
                      <div className="mt-3.5 rounded-xl bg-navy/90 p-3.5 flex items-start gap-2.5">
                        <Eye className="w-4 h-4 text-glacier shrink-0 mt-0.5" />
                        <p className="text-xs sm:text-sm text-ice">
                          <span className="font-semibold text-glacier">Visual Cue: </span>
                          {step.visual_cue}
                        </p>
                      </div>
                    )}

                    {step.ingredients_used?.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {step.ingredients_used.map((ing, i) => (
                          <span
                            key={i}
                            className="px-2.5 py-0.5 rounded-full bg-navy text-bluegrey text-xs font-medium"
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

        {recipe.uncertain_details?.length > 0 && (
          <div className="mt-8 rounded-2xl bg-midnight/80 border border-glacier/20 p-5">
            <h3 className="font-display text-sm font-bold text-softwhite flex items-center gap-2 mb-2.5">
              <AlertTriangle className="w-4 h-4 text-glacier" />
              Uncertain or Unspecified Details
            </h3>
            <ul className="list-disc list-inside space-y-1.5 text-sm text-bluegrey">
              {recipe.uncertain_details.map((detail, idx) => (
                <li key={idx}>{detail}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
