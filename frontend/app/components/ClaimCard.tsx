interface Claim {
  claim_text: string
  type: "performance" | "novelty" | "comparison" | "methodology"
  page: number
  line: number
  evidence_quote?: string
  trust_score: number
  trust_reason?: string
}

interface ClaimCardProps {
  claim: Claim
  index: number
  onLineClick: (page: number, line: number) => void
}

const TYPE_CONFIG = {
  performance: {
    icon: "🏆",
    label: "Performance",
    glow: "from-blue-500/20 to-cyan-500/10",
    border: "border-blue-500/30",
    badge:
      "bg-blue-500/15 text-blue-200 border border-blue-400/20",
    accent: "bg-blue-400",
  },
  novelty: {
    icon: "💡",
    label: "Novelty",
    glow: "from-purple-500/20 to-pink-500/10",
    border: "border-purple-500/30",
    badge:
      "bg-purple-500/15 text-purple-200 border border-purple-400/20",
    accent: "bg-purple-400",
  },
  comparison: {
    icon: "⚖️",
    label: "Comparison",
    glow: "from-emerald-500/20 to-green-500/10",
    border: "border-emerald-500/30",
    badge:
      "bg-emerald-500/15 text-emerald-200 border border-emerald-400/20",
    accent: "bg-emerald-400",
  },
  methodology: {
    icon: "🔬",
    label: "Methodology",
    glow: "from-orange-500/20 to-amber-500/10",
    border: "border-orange-500/30",
    badge:
      "bg-orange-500/15 text-orange-200 border border-orange-400/20",
    accent: "bg-orange-400",
  },
} as const

function getTrustColor(score: number): string {
  if (score >= 8) {
    return "from-emerald-400 to-green-500"
  }

  if (score >= 6) {
    return "from-yellow-400 to-orange-500"
  }

  return "from-red-400 to-red-500"
}

export default function ClaimCard({
  claim,
  index,
  onLineClick,
}: ClaimCardProps) {
  const typeConfig =
    TYPE_CONFIG[claim.type] || TYPE_CONFIG.methodology

  return (
    <div
      className={`
        group relative overflow-hidden
        rounded-2xl border backdrop-blur-xl
        bg-white/4
        ${typeConfig.border}
        shadow-[0_8px_30px_rgb(0,0,0,0.12)]
        transition-all duration-300
        hover:-translate-y-1
        hover:shadow-2xl
        hover:border-white/20
      `}
    >
      {/* Gradient Glow */}
      <div
        className={`
          absolute inset-0 opacity-60
          bg-linear-to-br ${typeConfig.glow}
        `}
      />

      {/* Glass Overlay */}
      <div className="absolute inset-0 bg-black/20 backdrop-blur-[2px]" />

      {/* Content */}
      <div className="relative z-10 p-5">
        {/* ───────── HEADER ───────── */}
        <div className="flex items-start justify-between mb-4">
          {/* Left */}
          <div className="flex items-center gap-3">
            {/* Number */}
            <div
              className="
                w-8 h-8 rounded-xl
                bg-white/5 border border-white/10
                flex items-center justify-center
                text-gray-300 text-xs font-semibold
                shadow-inner
              "
            >
              #{index}
            </div>

            {/* Badge */}
            <div
              className={`
                px-3 py-1.5 rounded-full
                text-xs font-semibold tracking-wide
                flex items-center gap-1.5
                ${typeConfig.badge}
              `}
            >
              <span>{typeConfig.icon}</span>
              <span>{typeConfig.label}</span>
            </div>
          </div>

          {/* Jump Button */}
          <button
            onClick={() =>
              onLineClick(claim.page, claim.line)
            }
            className="
              group/button
              px-3 py-1.5 rounded-xl
              bg-white/5 hover:bg-white/10
              border border-white/10
              text-gray-300 hover:text-white
              text-xs font-mono font-medium
              transition-all duration-200
              hover:scale-105
              active:scale-95
              backdrop-blur-md
            "
            title="Jump to this location in the paper"
          >
            <span className="flex items-center gap-1">
              P{claim.page} L{claim.line}
              <span className="transition-transform duration-200 group-hover/button:translate-x-0.5">
                →
              </span>
            </span>
          </button>
        </div>

        {/* ───────── CLAIM TEXT ───────── */}
        <div className="mb-5">
          <p
            className="
              text-white/95
              text-[15px]
              leading-7
              font-medium
              tracking-[0.01em]
            "
          >
            “{claim.claim_text}”
          </p>
        </div>

        {/* ───────── EVIDENCE ───────── */}
        {claim.evidence_quote && (
          <div
            className="
              relative mb-5 overflow-hidden
              rounded-2xl
              border border-white/10
              bg-black/20
              p-4
            "
          >
            {/* Accent Line */}
            <div
              className={`
                absolute left-0 top-0 h-full w-1
                ${typeConfig.accent}
              `}
            />

            <div className="pl-3">
              <p
                className="
                  text-[10px]
                  uppercase tracking-[0.2em]
                  text-gray-400
                  mb-2
                  font-semibold
                "
              >
                Supporting Evidence
              </p>

              <p
                className="
                  text-sm italic
                  text-gray-200/90
                  leading-6
                "
              >
                “{claim.evidence_quote}”
              </p>
            </div>
          </div>
        )}

        {/* ───────── TRUST SCORE ───────── */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <span
              className="
                text-xs font-medium
                text-gray-400 tracking-wide
              "
            >
              Trust Score
            </span>

            <div className="flex items-center gap-2">
              <div className="flex gap-1">
                {Array.from({ length: 10 }).map((_, i) => (
                  <div
                    key={i}
                    className={`
                      h-1.5 w-1.5 rounded-full
                      ${
                        i < claim.trust_score
                          ? "bg-white"
                          : "bg-white/10"
                      }
                    `}
                  />
                ))}
              </div>

              <span className="text-sm font-bold text-white">
                {claim.trust_score}
                <span className="text-gray-500 font-medium">
                  /10
                </span>
              </span>
            </div>
          </div>

          {/* Modern Progress Bar */}
          <div
            className="
              relative h-2 overflow-hidden rounded-full
              bg-white/5 border border-white/10
            "
          >
            <div
              className={`
                h-full rounded-full
                bg-linear-to-r ${getTrustColor(
                  claim.trust_score
                )}
                transition-all duration-500
                shadow-lg
              `}
              style={{
                width: `${claim.trust_score * 10}%`,
              }}
            />

            {/* Shine effect */}
            <div
              className="
                absolute inset-0
                bg-[linear-gradient(110deg,transparent,rgba(255,255,255,0.15),transparent)]
                animate-pulse
              "
            />
          </div>

          {/* Reason */}
          {claim.trust_reason && (
            <p
              className="
                mt-3 text-xs leading-5
                text-gray-400 italic
              "
            >
              {claim.trust_reason}
            </p>
          )}
        </div>
      </div>
    </div>
  )
}