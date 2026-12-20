import { useState } from 'react';
import { Clock, Eye, Mic } from 'lucide-react';

export default function TranscriptPanel({ transcript = [], visualObservations = [], onSeek }) {
  const [activeTab, setActiveTab] = useState('transcript');

  return (
    <div className="bg-white rounded-3xl border border-borderwarm p-6 sm:p-8 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-terracotta">
            Multimodal Evidence
          </span>
          <h3 className="font-display text-xl sm:text-2xl font-bold text-espresso mt-0.5">
            Speech &amp; Visual Timeline
          </h3>
        </div>

        <div className="inline-flex rounded-xl bg-sand p-1 border border-borderwarm">
          <button
            type="button"
            onClick={() => setActiveTab('transcript')}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold transition-all duration-200 ${
              activeTab === 'transcript'
                ? 'bg-white text-terracotta shadow-sm'
                : 'text-warmgrey hover:text-espresso'
            }`}
          >
            <Mic className="w-3.5 h-3.5" />
            Transcript ({transcript.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('visual')}
            className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold transition-all duration-200 ${
              activeTab === 'visual'
                ? 'bg-white text-sage-dark shadow-sm'
                : 'text-warmgrey hover:text-espresso'
            }`}
          >
            <Eye className="w-3.5 h-3.5" />
            Visual Cues ({visualObservations.length})
          </button>
        </div>
      </div>

      {activeTab === 'transcript' ? (
        transcript.length === 0 ? (
          <p className="text-sm text-warmgrey py-6 text-center bg-cream rounded-2xl border border-borderwarm">
            No spoken audio segments were detected in this video.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 max-h-80 overflow-y-auto pr-1">
            {transcript.map((seg, idx) => (
              <div
                key={`${seg.start_time}-${idx}`}
                className="flex items-start gap-3 p-4 rounded-2xl bg-cream hover:bg-sand/60 border border-borderwarm transition-colors duration-200"
              >
                <button
                  type="button"
                  onClick={() => onSeek?.(seg.start_seconds)}
                  title="Jump video to timestamp"
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-terracotta-light text-terracotta hover:bg-terracotta hover:text-white text-xs font-mono font-semibold shrink-0 transition-colors border border-terracotta/20"
                >
                  <Clock className="w-3 h-3" />
                  {seg.start_time}
                </button>
                <p className="text-sm text-espresso leading-relaxed">{seg.text}</p>
              </div>
            ))}
          </div>
        )
      ) : visualObservations.length === 0 ? (
        <p className="text-sm text-warmgrey py-6 text-center bg-cream rounded-2xl border border-borderwarm">
          No visual frame observations available.
        </p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 max-h-80 overflow-y-auto pr-1">
          {visualObservations.map((obs, idx) => (
            <div
              key={`${obs.timestamp}-${idx}`}
              className="p-4 rounded-2xl bg-cream hover:bg-sand/60 border border-borderwarm transition-colors duration-200 space-y-2.5"
            >
              <div className="flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onSeek?.(obs.timestamp_seconds)}
                  title="Jump video to timestamp"
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-terracotta-light text-terracotta hover:bg-terracotta hover:text-white text-xs font-mono font-semibold transition-colors border border-terracotta/20"
                >
                  <Clock className="w-3 h-3" />
                  {obs.timestamp}
                </button>
              </div>
              <p className="text-sm font-semibold text-espresso">{obs.action}</p>
              <p className="text-xs text-warmgrey leading-relaxed">
                <span className="font-semibold text-sage-dark">Visual cue:</span>{' '}
                {obs.visual_state}
              </p>
              {obs.ingredients_visible?.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {obs.ingredients_visible.map((item, i) => (
                    <span
                      key={i}
                      className="px-2.5 py-0.5 rounded-full bg-white border border-borderwarm text-[11px] font-medium text-espresso"
                    >
                      {item}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
