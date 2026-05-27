"use client";

import { useState, useRef, useEffect } from "react";
import axios from "axios";
import { api } from "../../lib/api";

/* ───────────────── TYPES ───────────────── */

interface ValidLocation {
  page_start: number;
  page_end: number;
  line_start?: number;
  line_end?: number;
  section?: string;
}

interface Message {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  validLocations?: ValidLocation[];
  timestamp: Date;
}

interface ChatPanelProps {
  paperId: number;
  onLineClick: (page: number, line: number) => void;
}

/* ───────────────── CITATION TYPES ───────────────── */

interface TextPart {
  type: "text";
  content: string;
}

interface CitationPart {
  type: "citation";
  page: number;
  line: number;
  isValid: boolean;
}

type AnswerPart = TextPart | CitationPart;

/* ───────────────── CITATION LOGIC ───────────────── */

function isCitationValid(page: number, validLocations: ValidLocation[]) {
  return validLocations.some(
    (l) => page >= l.page_start && page <= l.page_end
  );
}

function parseAnswerWithCitations(
  text: string,
  validLocations: ValidLocation[]
): AnswerPart[] {
  const regex = /\[P(\d+)\s+L(\d+)\]/g;
  const parts: AnswerPart[] = [];

  let last = 0;
  let m: RegExpExecArray | null;

  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) {
      parts.push({
        type: "text",
        content: text.slice(last, m.index),
      });
    }

    const page = Number(m[1]);
    const line = Number(m[2]);

    parts.push({
      type: "citation",
      page,
      line,
      isValid: isCitationValid(page, validLocations),
    });

    last = m.index + m[0].length;
  }

  if (last < text.length) {
    parts.push({
      type: "text",
      content: text.slice(last),
    });
  }

  return parts;
}

/* ───────────────── INLINE CITATION ───────────────── */

interface InlineCitationProps {
  page: number;
  line: number;
  isValid: boolean;
  onClick: () => void;
}

function InlineCitation({
  page,
  line,
  isValid,
  onClick,
}: InlineCitationProps) {
  return (
    <button
      onClick={onClick}
      className={`
        mx-1 px-1.5 py-px rounded text-[10px] font-mono transition
        ${
          isValid
            ? "bg-blue-500/15 text-blue-300 hover:bg-blue-500/25"
            : "text-gray-500"
        }
      `}
    >
      {page}·{line}
    </button>
  );
}

/* ───────────────── RICH LINE ───────────────── */

interface RichLineProps {
  text: string;
  validLocations: ValidLocation[];
  onLineClick: (page: number, line: number) => void;
}

function RichLine({
  text,
  validLocations,
  onLineClick,
}: RichLineProps) {
  const parts = parseAnswerWithCitations(text, validLocations);

  return (
    <>
      {parts.map((p, i) =>
        p.type === "text" ? (
          <span key={i}>{p.content}</span>
        ) : (
          <InlineCitation
            key={i}
            page={p.page}
            line={p.line}
            isValid={p.isValid}
            onClick={() => onLineClick(p.page, p.line)}
          />
        )
      )}
    </>
  );
}

/* ───────────────── RENDERED ANSWER ───────────────── */

interface RenderedAnswerProps {
  content: string;
  validLocations: ValidLocation[];
  onLineClick: (page: number, line: number) => void;
}

function RenderedAnswer({
  content,
  validLocations,
  onLineClick,
}: RenderedAnswerProps) {
  const lines = content.split("\n");

  return (
    <div className="space-y-2">
      {lines.map((line, i) => {
        const t = line.trim();

        if (!t) return <div key={i} className="h-2" />;

        // header
        if (/^#{1,3}\s/.test(t)) {
          return (
            <div key={i} className="text-white font-semibold text-[14px] mt-2">
              {t.replace(/^#{1,3}\s/, "")}
            </div>
          );
        }

        // bullet
        if (/^[•\-*]\s/.test(t)) {
          return (
            <div key={i} className="flex gap-2 text-gray-200 text-[13px]">
              <span className="text-blue-400">•</span>
              <RichLine
                text={t.replace(/^[•\-*]\s/, "")}
                validLocations={validLocations}
                onLineClick={onLineClick}
              />
            </div>
          );
        }

        return (
          <p key={i} className="text-gray-200 text-[13px] leading-6">
            <RichLine
              text={t}
              validLocations={validLocations}
              onLineClick={onLineClick}
            />
          </p>
        );
      })}
    </div>
  );
}

/* ───────────────── MAIN COMPONENT ───────────────── */

export default function ChatPanel({
  paperId,
  onLineClick,
}: ChatPanelProps) {
  const [isIndexed, setIsIndexed] = useState<boolean | null>(null);
  const [isIndexing, setIsIndexing] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [isAsking, setIsAsking] = useState(false);

  const ref = useRef<HTMLDivElement>(null);

  /* check index */
  useEffect(() => {
    axios
      .get(api.indexStatus(paperId))
      .then((r) => setIsIndexed(r.data.indexed))
      .catch(() => setIsIndexed(false));
  }, [paperId]);

  /* auto scroll */
  useEffect(() => {
    ref.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  /* index paper */
  async function handleIndex() {
    setIsIndexing(true);

    try {
      await axios.post(api.index(paperId));
      setIsIndexed(true);

      setMessages((m) => [
        ...m,
        {
          id: Date.now(),
          role: "system",
          content: "Paper is ready for chat ✨",
          timestamp: new Date(),
        },
      ]);
    } finally {
      setIsIndexing(false);
    }
  }

  /* ask question */
  async function handleAsk() {
    if (!question.trim()) return;

    const q = question;
    setQuestion("");
    setIsAsking(true);

    setMessages((m) => [
      ...m,
      {
        id: Date.now(),
        role: "user",
        content: q,
        timestamp: new Date(),
      },
    ]);

    try {
      const res = await axios.post(api.chat(paperId), {
        question: q,
      });

      setMessages((m) => [
        ...m,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: res.data.answer,
          validLocations: res.data.valid_locations || [],
          timestamp: new Date(),
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  }

  /* ENTER = send, SHIFT+ENTER = newline */
  function handleKeyDown(
    e: React.KeyboardEvent<HTMLTextAreaElement>
  ) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleAsk();
    }
  }

  /* ───────────────── LOADING ───────────────── */

  if (isIndexed === null) {
    return (
      <div className="h-full flex items-center justify-center bg-black text-gray-500 text-sm">
        Initializing chat…
      </div>
    );
  }

  /* ───────────────── INDEX SCREEN ───────────────── */

  if (!isIndexed && messages.length === 0) {
    return (
      <div className="h-full flex items-center justify-center bg-linear-to-b from-black via-gray-950 to-black">
        <div className="text-center max-w-md px-6">
          <div className="text-5xl mb-4">📄</div>
          <h2 className="text-white text-xl font-medium">
            Prepare your paper for chat
          </h2>
          <p className="text-gray-500 text-sm mt-2 leading-6">
            We index it once so you can ask questions instantly.
          </p>

          <button
            onClick={handleIndex}
            disabled={isIndexing}
            className="mt-6 px-6 py-2.5 rounded-2xl bg-white/5 hover:bg-white/10 border border-white/10 text-white text-sm"
          >
            {isIndexing ? "Indexing…" : "Index paper"}
          </button>

          <p className="text-[11px] text-gray-600 mt-4">
            Takes ~10–30 seconds
          </p>
        </div>
      </div>
    );
  }

  /* ───────────────── CHAT UI ───────────────── */

  return (
    <div className="h-full flex flex-col bg-linear-to-b from-black via-gray-950 to-black text-white">

      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-4">

        {messages.map((m) => {
          if (m.role === "user") {
            return (
              <div key={m.id} className="flex justify-end">
                <div className="max-w-[75%] bg-blue-600 px-4 py-2.5 rounded-2xl text-sm">
                  {m.content}
                </div>
              </div>
            );
          }

          if (m.role === "assistant") {
            return (
              <div key={m.id} className="flex justify-start">
                <div className="max-w-[85%] bg-white/5 border border-white/10 px-4 py-3 rounded-2xl">
                  <RenderedAnswer
                    content={m.content}
                    validLocations={m.validLocations || []}
                    onLineClick={onLineClick}
                  />
                </div>
              </div>
            );
          }

          return (
            <div key={m.id} className="text-center text-xs text-gray-500">
              {m.content}
            </div>
          );
        })}

        {isAsking && (
          <div className="text-gray-500 text-sm px-2">
            Thinking…
          </div>
        )}

        <div ref={ref} />
      </div>

      <div className="p-4 border-t border-white/10 bg-black/60">
        <div className="flex gap-2 max-w-3xl mx-auto">
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={2}
            placeholder="Ask something about the paper…"
            className="flex-1 bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-sm text-white resize-none"
          />

          <button
            onClick={handleAsk}
            className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-sm"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}