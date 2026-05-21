export const API_BASE_URL = 
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

export const api = {
  upload:  `${API_BASE_URL}/api/upload`,
  analyze: (paperId: number) => `${API_BASE_URL}/api/analyze/${paperId}`,
  paper:   (paperId: number) => `${API_BASE_URL}/api/paper/${paperId}`,
  health:  `${API_BASE_URL}/api/health`,
}