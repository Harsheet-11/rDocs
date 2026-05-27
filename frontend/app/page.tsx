"use client";

import { useState, useRef, useEffect } from "react";
import axios from "axios";
import { api } from "../lib/api";
import dynamic from "next/dynamic";

import PdfUploader from "./components/PdfUploader";
import ClaimCard from "./components/ClaimCard";
import ImplementationGuide from "./components/ImplementationGuide";
import ChatPanel from "./components/ChatPanel";
import type { PdfViewerHandle } from "./components/PdfViewer";

// ── Dynamic import — SSR disabled ──────────────────────────────────
const PdfViewer = dynamic(
  () => import("./components/PdfViewer"),
  {
    ssr: false,
    loading: () => (
      <div className="flex items-center justify-center h-full">
        <p className="text-gray-500 animate-pulse">Loading PDF viewer...</p>
      </div>
    ),
  }
);

interface Implementation {
  summary?: string;
  core_technique?: string;
  steps?: string[];
  requirements?: string[];
  code_example?: string;
  difficulty?: string;
  time_estimate?: string;
  key_challenges?: string[];
  datasets_needed?: string[];
  compute_requirements?: string;
}

interface PdfLine {
  page: number;
  line_on_page: number;
  global_line: number;
  text: string;
}

interface Claim {
  claim_text: string;
  type: "performance" | "novelty" | "comparison" | "methodology";
  page: number;
  line: number;
  evidence_quote?: string;
  trust_score: number;
  trust_reason?: string;
}

interface UploadResponse {
  success: boolean;
  paper_id: number;
  filename: string;
  total_pages: number;
  total_lines: number;
  lines: PdfLine[];
}

interface AnalysisResponse {
  success: boolean;
  paper_id: number;
  total_claims: number;
  verified_claims: number;
  claims: Claim[];
  implementation: Implementation;
  cached: boolean;
}

export default function HomePage() {
  const [implementation, setImplementation] = useState<Implementation>({});
  const [activeTab, setActiveTab] = useState<
    "claims" | "implementation" | "chat"
  >("claims");
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [paperId, setPaperId] = useState<number | null>(null);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [analysisComplete, setAnalysisComplete] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [activeLine, setActiveLine] = useState<number | null>(null);

  const [lines, setLines] = useState<PdfLine[]>([]);
  const [totalPages, setTotalPages] = useState<number | null>(null);
  const [paperFilename, setPaperFilename] = useState<string | null>(null);

  const pdfViewerRef = useRef<PdfViewerHandle>(null);

  // ── Fetch paper metadata whenever paperId changes ──
  useEffect(() => {
    if (paperId) {
      axios
        .get(api.paper(paperId))
        .then((res) => {
          // Backend returns: { paper: {...}, lines: [...], claims: [...] }
          setLines(res.data.lines);
          setTotalPages(res.data.paper.total_pages);
          setPaperFilename(res.data.paper.filename);
        })
        .catch((err) => {
          console.error("Failed to fetch paper data:", err);
        });
    }
  }, [paperId]);

  function tabClass(tab: string) {
    return `px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
      activeTab === tab
        ? "border-blue-500 text-white"
        : "border-transparent text-gray-500 hover:text-gray-300"
    }`;
  }

  function handleUploadSuccess(data: UploadResponse) {
    setUploadResult(data);
    setPaperId(data.paper_id);
    setClaims([]);
    setImplementation({});
    setAnalysisComplete(false);
    setAnalysisError(null);
    setActiveLine(null);
    setActiveTab("claims");
  }

  async function handleAnalyze() {
    if (!paperId) return;

    setIsAnalyzing(true);
    setAnalysisError(null);

    try {
      const response = await axios.post<AnalysisResponse>(
        api.analyze(paperId!)
      );
      setClaims(response.data.claims || []);
      setImplementation(response.data.implementation || {});
      setAnalysisComplete(true);
    } catch (err) {
      if (axios.isAxiosError(err)) {
        setAnalysisError(
          err.response?.data?.detail || "Analysis failed. Please try again."
        );
      } else {
        setAnalysisError("Network error. Is backend running?");
      }
    } finally {
      setIsAnalyzing(false);
    }
  }

  function handleLineClick(page: number, line: number) {
    if (pdfViewerRef.current) {
      pdfViewerRef.current.jumpToLine(page, line);
    }
  }

  function handleReset() {
    setUploadResult(null);
    setPaperId(null);
    setClaims([]);
    setImplementation({});
    setAnalysisComplete(false);
    setAnalysisError(null);
    setActiveLine(null);
    setLines([]);
    setTotalPages(null);
    setPaperFilename(null);
    setActiveTab("claims");
  }

  // ── LANDING PAGE ─────────────────────────────────────────────────
  if (!uploadResult) {
    return (
      <main className="relative min-h-screen overflow-hidden bg-[#040404] text-white">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(59,130,246,0.18),transparent_35%)]" />

        <div className="relative z-10 flex min-h-screen flex-col items-center justify-center px-8">
          <div className="max-w-5xl text-center">
            <div className="inline-flex items-center rounded-full border border-white/10 bg-white/5 px-5 py-2 text-xs tracking-[0.3em] text-gray-400 backdrop-blur-xl">
              RDOCS • AI RESEARCH INTELLIGENCE
            </div>

            <h1 className="mt-8 text-7xl font-semibold tracking-tight md:text-8xl">
              <span className="bg-linear-to-r from-white via-blue-100 to-blue-400 bg-clip-text text-transparent">
                RDocs
              </span>
            </h1>

            <p className="mx-auto mt-6 max-w-2xl text-xl leading-relaxed text-gray-400 md:text-2xl">
              Transform research papers into{" "}
              <span className="font-medium text-blue-200">
                structured intelligence
              </span>
            </p>

            <div className="mt-6 font-mono text-sm text-gray-500">
              analyzing → extracting → structuring → citing
            </div>

            <div className="mt-10 flex flex-wrap justify-center gap-3">
              {[
                "Line-level citations",
                "Evidence mapping",
                "AI claim extraction",
                "Trust scoring",
              ].map((item) => (
                <span
                  key={item}
                  className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm text-gray-300 backdrop-blur-xl transition hover:bg-white/10"
                >
                  {item}
                </span>
              ))}
            </div>
          </div>

          <div className="mt-14 w-full max-w-xl">
            <div className="rounded-3xl border border-white/10 bg-white/5 p-6 shadow-2xl backdrop-blur-2xl">
              <PdfUploader onUploadSuccess={handleUploadSuccess} />
            </div>
          </div>

          <div className="mt-16 grid w-full max-w-5xl grid-cols-1 gap-5 md:grid-cols-3">
            {[
              { icon: "📄", title: "Upload Paper", desc: "Drop any PDF research paper instantly" },
              { icon: "🔍", title: "Extract Structure", desc: "Every line indexed and searchable" },
              { icon: "🤖", title: "AI Intelligence", desc: "Claims, evidence & trust mapping" },
            ].map((step) => (
              <div
                key={step.title}
                className="group rounded-3xl border border-white/10 bg-white/4 p-7 backdrop-blur-xl transition-all duration-300 hover:-translate-y-1 hover:bg-white/[0.07]"
              >
                <div className="text-5xl">{step.icon}</div>
                <h3 className="mt-5 text-lg font-semibold text-white">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-gray-400">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </main>
    );
  }

  // ── MAIN APP ─────────────────────────────────────────────────────
  return (
    <main className="h-screen overflow-hidden bg-[#050505] text-white">
      {/* HEADER */}
      <header className="flex items-center justify-between border-b border-white/10 bg-black/40 px-6 py-4 backdrop-blur-2xl">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-semibold tracking-wide">
            Research Intelligence
          </h1>
          <span className="rounded-full border border-white/10 bg-white/5 px-4 py-1 text-sm text-gray-400">
            {uploadResult.filename} · {uploadResult.total_pages} pages ·{" "}
            {uploadResult.total_lines} lines
          </span>
          {analysisComplete && (
            <span className="rounded-full border border-emerald-500/20 bg-emerald-500/10 px-4 py-1 text-sm text-emerald-300">
              ✓ {claims.length} claims extracted
            </span>
          )}
        </div>

        <div className="flex items-center gap-3">
          {!analysisComplete ? (
            <button
              onClick={handleAnalyze}
              disabled={isAnalyzing}
              className={`rounded-xl px-5 py-2 text-sm font-medium transition-all ${
                isAnalyzing
                  ? "cursor-not-allowed bg-white/10 text-gray-500"
                  : "bg-blue-600 text-white hover:bg-blue-500"
              }`}
            >
              {isAnalyzing ? "Analyzing..." : "🤖 Analyze Paper"}
            </button>
          ) : (
            <button
              onClick={handleAnalyze}
              disabled={isAnalyzing}
              className="rounded-xl border border-white/10 bg-white/5 px-5 py-2 text-sm text-gray-300 transition hover:bg-white/10"
            >
              Re-analyze
            </button>
          )}
          <button
            onClick={handleReset}
            className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-gray-300 transition hover:bg-white/10"
          >
            ← New Upload
          </button>
        </div>
      </header>

      {/* ERROR BAR */}
      {analysisError && (
        <div className="border-b border-red-500/20 bg-red-500/10 px-6 py-3 text-sm text-red-300">
          ⚠️ {analysisError}
        </div>
      )}

      {/* PANELS */}
      <div className="flex h-[calc(100vh-73px)]">
        {/* ── LEFT PANEL — PDF VIEWER ── */}
        <div className="flex w-1/2 flex-col border-r border-gray-800 bg-gray-950">
          <div className="flex-shrink-0 border-b border-gray-800 bg-gray-900 px-4 py-3">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-gray-200">
              <span>📄</span>
              <span>
                {paperFilename || uploadResult.filename || "PDF Document"}
              </span>
            </h2>
            {totalPages && (
              <p className="mt-0.5 text-xs text-gray-500">
                {totalPages} pages
              </p>
            )}
          </div>

          <div className="flex-1 overflow-hidden">
            {paperId ? (
              <PdfViewer
                ref={pdfViewerRef}
                paperId={paperId}
                lines={lines}
              />
            ) : (
              <div className="flex h-full items-center justify-center text-gray-500">
                <p>Upload a paper to view it here</p>
              </div>
            )}
          </div>
        </div>

        {/* ── RIGHT PANEL — TABS ── */}
        <div className="flex w-1/2 flex-col">
          <div className="shrink-0 border-b border-gray-700 bg-gray-900 px-4 py-0">
            <div className="flex">
              <button onClick={() => setActiveTab("claims")} className={tabClass("claims")}>
                Claims{" "}
                {analysisComplete && (
                  <span className="ml-1 text-xs">({claims.length})</span>
                )}
              </button>
              <button onClick={() => setActiveTab("implementation")} className={tabClass("implementation")}>
                Implementation
              </button>
              <button onClick={() => setActiveTab("chat")} className={tabClass("chat")}>
                💬 Chat
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4">
            {/* ── CLAIMS TAB ── */}
            {activeTab === "claims" && (
              <>
                {!isAnalyzing && !analysisComplete && (
                  <div className="flex h-full flex-col items-center justify-center text-center">
                    <div className="mb-6 text-6xl">🤖</div>
                    <h3 className="mb-2 text-lg font-semibold text-white">Ready to Analyze</h3>
                    <p className="mb-6 max-w-xs text-sm text-gray-400">
                      Click Analyze to have AI extract claims with evidence
                      verification and an implementation guide.
                    </p>
                    <button
                      onClick={handleAnalyze}
                      className="rounded-lg bg-blue-600 px-6 py-3 font-medium text-white hover:bg-blue-500"
                    >
                      🤖 Analyze Paper
                    </button>
                  </div>
                )}

                {isAnalyzing && (
                  <div className="flex h-full flex-col items-center justify-center text-center">
                    <div className="mb-6 animate-pulse text-6xl">🔍</div>
                    <h3 className="mb-2 text-lg font-semibold text-white">Running AI Pipeline...</h3>
                    <p className="max-w-xs text-sm text-gray-400">
                      Three specialized agents are working in parallel:
                      extracting claims, verifying evidence, and building the
                      implementation guide.
                    </p>
                  </div>
                )}

                {analysisComplete && claims.length > 0 && (
                  <div>
                    <p className="mb-4 text-xs text-gray-500">
                      Click any location reference to jump to that line in the paper.
                    </p>
                    <div className="space-y-4">
                      {claims.map((claim, index) => (
                        <ClaimCard
                          key={index}
                          claim={claim}
                          index={index + 1}
                          onLineClick={handleLineClick}
                        />
                      ))}
                    </div>
                  </div>
                )}

                {analysisComplete && claims.length === 0 && (
                  <div className="flex h-full flex-col items-center justify-center text-center">
                    <div className="mb-4 text-6xl">🤷</div>
                    <h3 className="mb-2 font-semibold text-white">No Claims Found</h3>
                    <p className="max-w-xs text-sm text-gray-400">
                      Try a different paper or click Re-analyze.
                    </p>
                  </div>
                )}
              </>
            )}

            {/* ── IMPLEMENTATION TAB ── */}
            {activeTab === "implementation" && (
              <>
                {!analysisComplete && (
                  <div className="flex h-full flex-col items-center justify-center text-center">
                    <div className="mb-4 text-6xl">📋</div>
                    <p className="text-sm text-gray-400">
                      Analyze the paper first to see the implementation guide.
                    </p>
                  </div>
                )}
                {analysisComplete && (
                  <ImplementationGuide implementation={implementation} />
                )}
              </>
            )}

            {/* ── CHAT TAB ── */}
            {activeTab === "chat" && paperId && (
              <ChatPanel paperId={paperId} onLineClick={handleLineClick} />
            )}
          </div>
        </div>
      </div>
    </main>
  );
}