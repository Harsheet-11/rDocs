// frontend/app/components/ImplementationGuide.tsx
//
// WHAT THIS FILE DOES:
// Displays the implementation guide extracted by the AI
// Shows: summary, steps, requirements, code example, difficulty, time
//
// NEW IN PHASE 3: this whole component is new
// The right panel now has TWO tabs: Claims | Implementation

interface Implementation {
  summary?: string
  core_technique?: string
  steps?: string[]
  requirements?: string[]
  code_example?: string
  difficulty?: string
  time_estimate?: string
  key_challenges?: string[]
  datasets_needed?: string[]
  compute_requirements?: string
}

interface ImplementationGuideProps {
  implementation: Implementation
}

// Map difficulty to colors
const DIFFICULTY_COLORS: Record<string, string> = {
  "beginner":       "bg-green-900/50 text-green-400 border-green-700",
  "intermediate":   "bg-yellow-900/50 text-yellow-400 border-yellow-700",
  "advanced":       "bg-orange-900/50 text-orange-400 border-orange-700",
  "research-level": "bg-red-900/50 text-red-400 border-red-700",
}

export default function ImplementationGuide({ implementation }: ImplementationGuideProps) {
  
  const difficultyClass = DIFFICULTY_COLORS[implementation.difficulty || ""] 
    || "bg-gray-800 text-gray-400 border-gray-600"
  
  return (
    <div className="space-y-5">
      {/* ── SUMMARY ── */}
      {implementation.summary && (
        <div className="p-4 bg-gray-800 rounded-lg border border-gray-700">
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-2">
            Summary
          </h3>
          <p className="text-white text-sm leading-relaxed">
            {implementation.summary}
          </p>
        </div>
      )}

      {/* ── CORE TECHNIQUE ── */}
      {implementation.core_technique && (
        <div>
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-2">
            Core Technique
          </h3>
          <p className="text-gray-300 text-sm leading-relaxed">
            {implementation.core_technique}
          </p>
        </div>
      )}

      {/* ── METADATA ROW: Difficulty + Time + Compute ── */}
      <div className="flex flex-wrap gap-2">
        {implementation.difficulty && (
          <span className={`
            px-3 py-1 rounded-full text-xs font-medium border
            ${difficultyClass}
          `}>
            🎯 {implementation.difficulty}
          </span>
        )}
        {implementation.time_estimate && (
          <span className="px-3 py-1 bg-blue-900/50 text-blue-400 border border-blue-700 rounded-full text-xs">
            ⏱️ {implementation.time_estimate}
          </span>
        )}
        {implementation.compute_requirements && (
          <span className="px-3 py-1 bg-purple-900/50 text-purple-400 border border-purple-700 rounded-full text-xs">
            💻 {implementation.compute_requirements}
          </span>
        )}
      </div>

      {/* ── IMPLEMENTATION STEPS ── */}
      {implementation.steps && implementation.steps.length > 0 && (
        <div>
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-3">
            Implementation Steps
          </h3>
          <ol className="space-y-2">
            {implementation.steps.map((step, index) => (
              <li key={index} className="flex gap-3 text-sm">
                {/* Step number bubble */}
                <span className="shrink-0 w-6 h-6 bg-blue-700 text-white 
                                 rounded-full flex items-center justify-center 
                                 text-xs font-bold mt-0.5">
                  {index + 1}
                </span>
                <span className="text-gray-300 leading-relaxed">{step}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      {/* ── REQUIREMENTS ── */}
      {implementation.requirements && implementation.requirements.length > 0 && (
        <div>
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-2">
            Requirements
          </h3>
          <div className="flex flex-wrap gap-2">
            {implementation.requirements.map((req, index) => (
              <span key={index}
                className="px-2 py-1 bg-gray-800 border border-gray-700 
                           text-gray-300 text-xs rounded font-mono">
                {req}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* ── CODE EXAMPLE ── */}
      {implementation.code_example && (
        <div>
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-2">
            Code Example
          </h3>
          <pre className="p-4 bg-gray-950 border border-gray-700 rounded-lg 
                          overflow-x-auto text-xs text-green-400 leading-relaxed">
            <code>{implementation.code_example}</code>
          </pre>
        </div>
      )}

      {/* ── KEY CHALLENGES ── */}
      {implementation.key_challenges && implementation.key_challenges.length > 0 && (
        <div>
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-2">
            Key Challenges
          </h3>
          <ul className="space-y-1">
            {implementation.key_challenges.map((c, i) => (
              <li key={i} className="flex gap-2 text-sm text-gray-300">
                <span className="text-yellow-500 shrink-0">⚠️</span>
                {c}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* ── DATASETS ── */}
      {implementation.datasets_needed && implementation.datasets_needed.length > 0 && (
        <div>
          <h3 className="text-gray-400 text-xs uppercase tracking-wider mb-2">
            Datasets Needed
          </h3>
          <div className="flex flex-wrap gap-2">
            {implementation.datasets_needed.map((d, i) => (
              <span key={i}
                className="px-2 py-1 bg-gray-800 border border-gray-700 
                           text-gray-300 text-xs rounded">
                📊 {d}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}