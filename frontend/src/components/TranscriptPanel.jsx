import { useState } from 'react';
import { Clock, Eye, Mic } from 'lucide-react';

export default function TranscriptPanel({ transcript = [], visualObservations = [], onSeek }) {
  const [activeTab, setActiveTab] = useState('transcript');

  return (
    <div className="bg-navy rounded-3xl border border-glacier/10 p-6 sm:p-8 shadow-xl shadow-midnight/50">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-widest text-glacier">
            Multimodal Evidence
          </span>
          <h3 className="font-display text-lg sm:text-xl font-bold text-softwhite mt-0.5">
            Speech &amp; Visual Timeline
          </h3>
        </div>

        <div className="inline-flex rounded-xl bg-midnight p-1">
          <button
            type="button"
            onClick={() => setActiveTab('transcript')}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-all duration-200 ${
              activeTab === 'transcript'
                ? 'bg-glacier text-midnight shadow-sm'
                : 'text-bluegrey hover:text-ice'
            }`}
          >
            <Mic className="w-3.5 h-3.5" />
            Transcript ({transcript.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('visual')}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-all duration-200 ${
              activeTab === 'visual'
                ? 'bg-glacier text-midnight shadow-sm'
                : 'text-bluegrey hover:text-ice'
            }`}
          >
            <Eye className="w-3.5 h-3.5" />
            Visual Cues ({visualObservations.length})
          </button>
        </div>
      </div>

      {activeTab === 'transcript' ? (
        transcript.length === 0 ? (
          <p className="text-sm text-bluegrey py-4">
            No spoken audio segments were detected in this video.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-80 overflow-y-auto pr-1">
            {transcript.map((seg, idx) => (
              <div
                key={`${seg.start_time}-${idx}`}
                className="flex items-start gap-3 p-3.5 rounded-2xl bg-midnight/70 hover:bg-midnight transition-colors duration-200"
              >
                <button
                  type="button"
                  onClick={() => onSeek?.(seg.start_seconds)}
                  title="Jump video to timestamp"
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-glacier/15 text-glacier hover:bg-glacier hover:text-midnight text-xs font-mono font-semibold shrink-0 transition-colors"
                >
                  <Clock className="w-3 h-3" />
                  {seg.start_time}
                </button>
                <p className="text-sm text-softwhite leading-relaxed">{seg.text}</p>
              </div>
            ))}
          </div>
        )
      ) : visualObservations.length === 0 ? (
        <p className="text-sm text-bluegrey py-4">No visual frame observations available.</p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-80 overflow-y-auto pr-1">
          {visualObservations.map((obs, idx) => (
            <div
              key={`${obs.timestamp}-${idx}`}
              className="p-4 rounded-2xl bg-midnight/70 hover:bg-midnight transition-colors duration-200 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onSeek?.(obs.timestamp_seconds)}
                  className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg bg-glacier/15 text-glacier hover:bg-glacier hover:text-midnight text-xs font-mono font-semibold transition-colors"
                >
                  <Clock className="w-3 h-3" />
                  {obs.timestamp}
                </button>
                <span className="text-[11px] font-semibold uppercase tracking-wide text-bluegrey">
                  Confidence: <span className="text-ice">{obs.confidence}</span>
                </span>
              </div>
              <p className="text-sm font-semibold text-softwhite">{obs.action}</p>
              <p className="text-xs text-bluegrey leading-relaxed">
                <span className="font-semibold text-ice">Visual cue:</span> {obs.visual_state}
              </p>
              {obs.ingredients_visible?.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {obs.ingredients_visible.map((item, i) => (
                    <span
                      key={i}
                      className="px-2.5 py-0.5 rounded-full bg-navy text-[11px] text-ice"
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
