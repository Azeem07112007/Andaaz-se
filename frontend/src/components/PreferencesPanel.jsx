import { useState } from 'react';
import {
  BookmarkCheck,
  ChevronDown,
  ChevronUp,
  Flame,
  Minus,
  Plus,
  SlidersHorizontal,
  Sparkles,
  Users,
} from 'lucide-react';

const SPICE_LEVELS = ['Very Mild', 'Mild', 'Medium', 'Spicy', 'Extra Spicy'];
const OIL_OPTIONS = ['Less', 'Normal', 'More'];
const SALT_OPTIONS = ['Low', 'Moderate', 'Normal'];
const TASTE_OPTIONS = ['Balanced', 'Tangy', 'Sweet', 'Savory'];
const DIETARY_OPTIONS = ['No Restriction', 'Vegetarian', 'Vegan', 'Egg-free'];

function OptionPills({ label, options, value, onChange, tone = 'terracotta' }) {
  const activeClass =
    tone === 'sage'
      ? 'bg-sage text-white border-sage shadow-sm'
      : 'bg-terracotta text-white border-terracotta shadow-sm';

  return (
    <div>
      <label className="block text-xs font-semibold uppercase tracking-wider text-warmgrey mb-2">
        {label}
      </label>
      <div className="flex flex-wrap gap-2">
        {options.map((opt) => {
          const selected = value === opt;
          return (
            <button
              key={opt}
              type="button"
              onClick={() => onChange(opt)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border transition-all duration-150 ${
                selected
                  ? activeClass
                  : 'bg-cream text-espresso border-borderwarm hover:border-terracotta/40'
              }`}
            >
              {opt}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default function PreferencesPanel({
  preferences,
  onChange,
  onSaveDefault,
  isSavingDefault,
  defaultSavedMsg,
  hasResult,
  onPersonalizeNow,
  isPersonalizing,
}) {
  const [expanded, setExpanded] = useState(true);

  const updateField = (field, val) => {
    onChange({ ...preferences, [field]: val });
  };

  return (
    <section className="bg-white rounded-3xl border border-borderwarm p-6 sm:p-8 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-terracotta-light text-terracotta flex items-center justify-center shrink-0">
            <SlidersHorizontal className="w-5 h-5" />
          </div>
          <div>
            <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta">
              Cook It Your Way &bull; Personalization
            </span>
            <h2 className="font-display text-xl sm:text-2xl font-bold text-espresso mt-0.5">
              Tailor the Recipe to Your Kitchen
            </h2>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <span className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-sage-light text-sage-dark text-xs font-semibold border border-sage/20">
            {preferences.servings} {preferences.servings === 1 ? 'Serving' : 'Servings'} &bull;{' '}
            {preferences.spice_level} &bull; {preferences.dietary_preference}
          </span>
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-cream hover:bg-sand text-espresso border border-borderwarm text-xs font-semibold transition-colors"
          >
            <span>{expanded ? 'Collapse' : 'Customize'}</span>
            {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {expanded && (
        <div className="mt-6 pt-6 border-t border-borderwarm space-y-6">
          {/* Row 1: Servings + Spice Level */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-4">
              <label className="block text-xs font-semibold uppercase tracking-wider text-warmgrey mb-2">
                Number of Servings
              </label>
              <div className="inline-flex items-center gap-3 bg-cream border border-borderwarm rounded-2xl p-1.5">
                <button
                  type="button"
                  onClick={() => updateField('servings', Math.max(1, preferences.servings - 1))}
                  aria-label="Decrease servings"
                  className="w-9 h-9 rounded-xl bg-white hover:bg-terracotta hover:text-white border border-borderwarm flex items-center justify-center text-espresso transition-colors"
                >
                  <Minus className="w-4 h-4" />
                </button>
                <div className="flex items-center gap-1.5 px-3 min-w-[5rem] justify-center">
                  <Users className="w-4 h-4 text-terracotta" />
                  <span className="font-display text-lg font-bold text-espresso">
                    {preferences.servings}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => updateField('servings', Math.min(20, preferences.servings + 1))}
                  aria-label="Increase servings"
                  className="w-9 h-9 rounded-xl bg-white hover:bg-terracotta hover:text-white border border-borderwarm flex items-center justify-center text-espresso transition-colors"
                >
                  <Plus className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="lg:col-span-8">
              <OptionPills
                label="Spice Level"
                options={SPICE_LEVELS}
                value={preferences.spice_level}
                onChange={(val) => updateField('spice_level', val)}
              />
            </div>
          </div>

          {/* Row 2: Oil, Salt, Taste */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <OptionPills
              label="Oil Preference"
              options={OIL_OPTIONS}
              value={preferences.oil_preference}
              onChange={(val) => updateField('oil_preference', val)}
              tone="sage"
            />
            <OptionPills
              label="Salt Preference"
              options={SALT_OPTIONS}
              value={preferences.salt_preference}
              onChange={(val) => updateField('salt_preference', val)}
              tone="sage"
            />
            <OptionPills
              label="Taste Preference"
              options={TASTE_OPTIONS}
              value={preferences.taste_preference}
              onChange={(val) => updateField('taste_preference', val)}
            />
          </div>

          {/* Row 3: Dietary + Additional Instructions */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-6">
              <OptionPills
                label="Dietary Preference"
                options={DIETARY_OPTIONS}
                value={preferences.dietary_preference}
                onChange={(val) => updateField('dietary_preference', val)}
                tone="sage"
              />
            </div>

            <div className="lg:col-span-6">
              <label
                htmlFor="additional-instructions"
                className="block text-xs font-semibold uppercase tracking-wider text-warmgrey mb-2"
              >
                Optional Additional Instructions
              </label>
              <textarea
                id="additional-instructions"
                rows={2}
                maxLength={500}
                value={preferences.additional_instructions}
                onChange={(e) => updateField('additional_instructions', e.target.value)}
                placeholder="e.g., Avoid cashews, make it kid-friendly, or use air-fryer notes..."
                className="w-full rounded-xl bg-cream border border-borderwarm px-3.5 py-2.5 text-sm text-espresso placeholder:text-warmgrey/70 focus:outline-none focus:border-terracotta focus:ring-2 focus:ring-terracotta/15"
              />
            </div>
          </div>

          {/* Profile Save & Live Re-Personalize Actions */}
          <div className="pt-4 border-t border-borderwarm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={isSavingDefault}
                onClick={onSaveDefault}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-sage-light hover:bg-sage text-sage-dark hover:text-white border border-sage/30 text-xs font-semibold transition-all duration-200"
              >
                <BookmarkCheck className="w-4 h-4" />
                <span>{isSavingDefault ? 'Saving Profile...' : 'Save as Default Profile'}</span>
              </button>

              {defaultSavedMsg && (
                <span className="text-xs font-medium text-sage-dark">{defaultSavedMsg}</span>
              )}
              {!defaultSavedMsg && (
                <span className="text-xs text-warmgrey">
                  Changes apply to this recipe without overwriting your saved profile unless you save.
                </span>
              )}
            </div>

            {hasResult && (
              <button
                type="button"
                disabled={isPersonalizing}
                onClick={onPersonalizeNow}
                className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-terracotta hover:bg-terracotta-dark disabled:bg-warmgrey/30 text-white text-xs sm:text-sm font-semibold shadow-sm transition-all duration-200 shrink-0"
              >
                {isPersonalizing ? (
                  <Flame className="w-4 h-4 animate-pulse" />
                ) : (
                  <Sparkles className="w-4 h-4" />
                )}
                <span>
                  {isPersonalizing ? 'Adapting Recipe...' : 'Apply & Personalize Recipe'}
                </span>
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
