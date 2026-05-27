export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

export const api = {
  upload: `${API_BASE_URL}/api/upload`,
  analyze: (paperId: number) => `${API_BASE_URL}/api/analyze/${paperId}`,
  paper: (paperId: number) => `${API_BASE_URL}/api/paper/${paperId}`,
  health: `${API_BASE_URL}/api/health`,
  indexStatus: (paperId: number) => `${API_BASE_URL}/api/index-status/${paperId}`,
  index: (paperId: number) => `${API_BASE_URL}/api/index/${paperId}`,
  chat: (paperId: number) => `${API_BASE_URL}/api/chat/${paperId}`,
  pdfFile:     (id: number) => `${API_BASE_URL}/api/pdf/${id}`,
}