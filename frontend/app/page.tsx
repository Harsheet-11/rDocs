"use client"

import { useState } from "react"
import PdfUploader from "./components/PdfUploader"

interface PdfLine {
  page: number
  line_on_page: number
  global_line: number
  text: string
}

interface UploadResponse {
  success: boolean
  filename: string
  total_pages: number
  total_lines: number
  lines: PdfLine[]
}

export default function HomePage() {
  const [uploadResult, setUploadResult] =
    useState<UploadResponse | null>(null)

  const [activeLine, setActiveLine] = useState<number | null>(null)

  function handleUploadSuccess(data: UploadResponse) {
    setUploadResult(data)
    setActiveLine(null)
  }

  function handleReset() {
    setUploadResult(null)
    setActiveLine(null)
  }

  if (!uploadResult) {
    return (
      <main className="min-h-screen bg-black text-white overflow-hidden relative">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(59,130,246,0.15),transparent_40%)]" />

        <div className="relative z-10 flex min-h-screen flex-col items-center justify-center px-8">
          <div className="text-center max-w-4xl">
            <div className="inline-flex items-center rounded-full border border-white/10 bg-white/5 px-4 py-1 text-xs tracking-[0.25em] text-gray-400 backdrop-blur-sm">
              RDocs • AI Research Intelligence
            </div>

            <h1 className="mt-8 text-7xl md:text-8xl font-semibold tracking-tight">
              <span className="bg-linear-to-r from-white via-blue-100 to-blue-400 bg-clip-text text-transparent">
                RDocs
              </span>
            </h1>

            <p className="mt-6 text-xl md:text-2xl text-gray-400 leading-relaxed">
              Turn research papers into{" "}
              <span className="text-blue-200 font-medium">
                structured intelligence
              </span>
            </p>

            <div className="mt-6 font-mono text-sm text-gray-500">
              analyzing → extracting → structuring → citing
            </div>

            <div className="mt-10 flex flex-wrap justify-center gap-3">
              {[
                "Line-level citations",
                "Claim extraction",
                "Evidence mapping",
              ].map((item) => (
                <span
                  key={item}
                  className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-gray-300 backdrop-blur-sm"
                >
                  {item}
                </span>
              ))}
            </div>
          </div>

          <div className="mt-14 w-full max-w-xl">
            <PdfUploader onUploadSuccess={handleUploadSuccess} />
          </div>

          <div className="mt-16 grid w-full max-w-3xl grid-cols-1 gap-5 md:grid-cols-3">
            {[
              {
                icon: "📄",
                title: "Upload PDF",
                desc: "Drop any research paper",
              },
              {
                icon: "🔍",
                title: "Extract Text",
                desc: "View structured paper lines",
              },
              {
                icon: "🤖",
                title: "AI Analysis",
                desc: "Coming in Phase 3",
              },
            ].map((step) => (
              <div
                key={step.title}
                className="rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur-md transition hover:bg-white/10"
              >
                <div className="text-4xl">{step.icon}</div>

                <h3 className="mt-4 text-lg font-semibold text-white">
                  {step.title}
                </h3>

                <p className="mt-2 text-sm leading-relaxed text-gray-400">
                  {step.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </main>
    )
  }

  return (
    <main className="h-screen overflow-hidden bg-[#050505] text-white">
      <header className="flex items-center justify-between border-b border-white/10 bg-black/40 px-6 py-4 backdrop-blur-xl">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-semibold tracking-wide">
            Research Intelligence
          </h1>

          <span className="rounded-full border border-white/10 bg-white/5 px-4 py-1 text-sm text-gray-400">
            {uploadResult.filename} · {uploadResult.total_pages} pages ·{" "}
            {uploadResult.total_lines} lines
          </span>
        </div>

        <button
          onClick={handleReset}
          className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-gray-300 transition hover:bg-white/10"
        >
          ← New Upload
        </button>
      </header>

      <div className="flex h-[calc(100vh-73px)]">
        <div className="flex w-1/2 flex-col border-r border-white/10">
          <div className="border-b border-white/10 bg-black/30 px-5 py-3 backdrop-blur-xl">
            <h2 className="text-xs font-semibold uppercase tracking-[0.25em] text-gray-400">
              Paper Text
            </h2>
          </div>

          <div className="flex-1 overflow-y-auto px-4 py-4 font-mono text-sm">
            <div className="space-y-1">
              {uploadResult.lines.map((line) => (
                <div
                  key={line.global_line}
                  onClick={() => setActiveLine(line.global_line)}
                  className={`
                    group flex cursor-pointer gap-4 rounded-xl px-3 py-2 transition-all
                    ${
                      activeLine === line.global_line
                        ? "border border-blue-500/30 bg-blue-500/10"
                        : "hover:bg-white/4"
                    }
                  `}
                >
                  <span className="w-16 shrink-0 text-right text-xs text-gray-600">
                    P{line.page}L{line.line_on_page}
                  </span>

                  <span className="text-gray-700">│</span>

                  <span
                    className={`leading-7 transition-colors ${
                      activeLine === line.global_line
                        ? "text-blue-100"
                        : "text-gray-300 group-hover:text-white"
                    }`}
                  >
                    {line.text}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="flex w-1/2 flex-col">
          <div className="border-b border-white/10 bg-black/30 px-5 py-3 backdrop-blur-xl">
            <h2 className="text-xs font-semibold uppercase tracking-[0.25em] text-gray-400">
              Analysis
            </h2>
          </div>

          <div className="flex flex-1 flex-col items-center justify-center px-8 text-center">
            <div className="rounded-3xl border border-white/10 bg-white/5 p-10 backdrop-blur-xl">
              <div className="text-7xl">🤖</div>

              <h3 className="mt-6 text-2xl font-semibold">
                AI Analysis Coming Soon
              </h3>

              <p className="mx-auto mt-4 max-w-md leading-relaxed text-gray-400">
                Extract claims, verify evidence, generate implementation
                insights, and map references directly to source lines.
              </p>

              <p className="mt-6 text-sm text-gray-500">
                Click any line on the left to inspect it.
              </p>

              {activeLine && (
                <div className="mt-6 inline-flex items-center rounded-full border border-blue-500/30 bg-blue-500/10 px-4 py-2 text-sm text-blue-200">
                  Active Line: {activeLine}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </main>
  )
}