"use client"

import {
  useState,
  useEffect,
  useRef,
  useImperativeHandle,
  forwardRef,
} from "react"

import { Document, Page, pdfjs } from "react-pdf"
import "react-pdf/dist/Page/AnnotationLayer.css"
import "react-pdf/dist/Page/TextLayer.css"

import { api } from "../../lib/api"

pdfjs.GlobalWorkerOptions.workerSrc = `https://unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`

export interface PdfLine {
  global_line: number
  page: number
  line_on_page: number
  text: string
}

interface PdfViewerProps {
  paperId: number
  lines: PdfLine[]
}

export interface PdfViewerHandle {
  jumpToLine: (page: number, line: number) => void
}

const PdfViewer = forwardRef<PdfViewerHandle, PdfViewerProps>(
  function PdfViewer({ paperId, lines }, ref) {
    const [numPages, setNumPages] = useState<number | null>(null)
    const [pageWidth, setPageWidth] = useState<number>(800)
    const [loadError, setLoadError] = useState<string | null>(null)

    const containerRef = useRef<HTMLDivElement>(null)
    const pageRefs = useRef<Map<number, HTMLDivElement>>(new Map())
    const highlightedElementsRef = useRef<HTMLElement[]>([])

    useEffect(() => {
      function updateWidth() {
        if (containerRef.current) {
          setPageWidth(containerRef.current.clientWidth - 32)
        }
      }

      updateWidth()
      window.addEventListener("resize", updateWidth)
      return () => window.removeEventListener("resize", updateWidth)
    }, [])

    function clearHighlights() {
      highlightedElementsRef.current.forEach((el) => {
        el.classList.remove("pdf-highlight")
      })
      highlightedElementsRef.current = []
    }

    function highlightTextInPage(pageNumber: number, searchText: string) {
      const pageElement = pageRefs.current.get(pageNumber)
      if (!pageElement) return false

      const textLayer = pageElement.querySelector(
        ".react-pdf__Page__textContent"
      ) as HTMLElement | null

      if (!textLayer) return false

      const spans = Array.from(
        textLayer.querySelectorAll("span")
      ) as HTMLSpanElement[]

      const cleanSearch = searchText.trim().toLowerCase().substring(0, 50)
      if (cleanSearch.length < 3) return false

      let foundSpan: HTMLSpanElement | null = null

      for (const span of spans) {
        const text = (span.textContent || "").toLowerCase()
        if (text.includes(cleanSearch.substring(0, 15))) {
          foundSpan = span
          break
        }
      }

      if (!foundSpan) {
        const fallback = cleanSearch.split(/\s+/).slice(0, 3).join(" ")
        for (const span of spans) {
          if ((span.textContent || "").toLowerCase().includes(fallback)) {
            foundSpan = span
            break
          }
        }
      }

      if (!foundSpan) {
        pageElement.scrollIntoView({ behavior: "smooth", block: "start" })
        return false
      }

      const index = spans.indexOf(foundSpan)

      const spansToHighlight = [foundSpan]
      for (let i = 1; i <= 3 && index + i < spans.length; i++) {
        spansToHighlight.push(spans[index + i])
      }

      spansToHighlight.forEach((span) => {
        span.classList.add("pdf-highlight")
        highlightedElementsRef.current.push(span)
      })

      foundSpan.scrollIntoView({ behavior: "smooth", block: "center" })

      setTimeout(clearHighlights, 4000)

      return true
    }

    useImperativeHandle(ref, () => ({
      jumpToLine: (page: number, line: number) => {
        const lineData = lines.find(
          (l) => l.page === page && l.line_on_page === line
        )

        if (!lineData) {
          const pageEl = pageRefs.current.get(page)
          pageEl?.scrollIntoView({ behavior: "smooth", block: "start" })
          return
        }

        clearHighlights()

        setTimeout(() => {
          highlightTextInPage(page, lineData.text)
        }, 100)
      },
    }))

    return (
      <div
        ref={containerRef}
        className="h-full overflow-y-auto bg-gray-950 px-4 py-2"
      >
        {loadError && (
          <div className="p-3 mb-3 text-red-400 bg-red-950 rounded">
            {loadError}
          </div>
        )}

        <Document
          file={api.pdfFile(paperId)}
          onLoadSuccess={({ numPages }) => {
            setNumPages(numPages)
            setLoadError(null)
          }}
          onLoadError={(err) => {
            setLoadError(err.message)
          }}
          loading={<div className="text-gray-500 p-6">Loading PDF...</div>}
        >
          {numPages &&
            Array.from({ length: numPages }, (_, i) => i + 1).map(
              (pageNumber) => (
                <div
                  key={pageNumber}
                  ref={(el) => {
                    if (el) pageRefs.current.set(pageNumber, el)
                  }}
                  className="mb-6 mx-auto shadow-2xl"
                >
                  <div className="text-center text-xs text-gray-500 mb-1">
                    Page {pageNumber}
                  </div>

                  <Page
                    pageNumber={pageNumber}
                    width={pageWidth}
                    renderTextLayer={true}
                    renderAnnotationLayer={true}
                  />
                </div>
              )
            )}
        </Document>
      </div>
    )
  }
)

export default PdfViewer