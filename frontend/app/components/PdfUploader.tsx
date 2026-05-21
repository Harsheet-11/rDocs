"use client"

import { useState, useRef } from "react"

import axios from "axios"
import { api } from "../../lib/api"

  
// Type for each extracted PDF line
export interface PdfLine {
  page: number           
  line_on_page: number   
  global_line: number    
  text: string           
}

// API response structure after upload
interface UploadResponse {
  success: boolean
  paper_id: number
  filename: string
  total_pages: number
  total_lines: number
  lines: {
    page: number
    line_on_page: number
    global_line: number
    text: string
  }[]
}

// Props received from parent component
export interface PdfUploaderProps {
  onUploadSuccess: (data: UploadResponse) => void
 
}

export default function PdfUploader({ onUploadSuccess }: PdfUploaderProps) {

  const [isDragging, setIsDragging] = useState(false)

  const [isUploading, setIsUploading] = useState(false)

  const [error, setError] = useState<string | null>(null)

  const [uploadProgress, setUploadProgress] = useState(0)

  const fileInputRef = useRef<HTMLInputElement>(null)

  function validateFile(file: File): string | null {

    // Allow only PDF
    if (file.type !== "application/pdf") {
      return "Please upload a PDF file only."
    }

    const maxSize = 50 * 1024 * 1024
    if (file.size > maxSize) {
      return `File too large. Maximum size is 50MB. Your file is ${Math.round(file.size / (1024 * 1024))}MB.`
    }
    
    return null   
  }

  async function uploadFile(file: File) {

    setError(null)

    const validationError = validateFile(file)
    if (validationError) {
      setError(validationError)
      return   
    }

    // Start upload
    setIsUploading(true)
    setUploadProgress(0)
    
    try {

      const formData = new FormData()
      formData.append("file", file)

      const response = await axios.post<UploadResponse>(
        api.upload,
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
                const progress = Math.round(
                  (progressEvent.loaded / progressEvent.total) * 100
                )
                setUploadProgress(progress)
              }
            }
          }
        )

      // Send uploaded data to parent
      onUploadSuccess(response.data)

    } catch (err) {

      if (axios.isAxiosError(err)) {

        const errorMessage = err.response?.data?.detail || "Upload failed. Please try again."
        setError(errorMessage)
      } else {
        setError("Something went wrong. Please check your internet connection.")
      }
    } finally {
      
      // Reset upload state
      setIsUploading(false)
      setUploadProgress(0)
    }
  }

  // Triggered while dragging file
  function handleDragOver(e: React.DragEvent<HTMLDivElement>) {

    e.preventDefault()
    setIsDragging(true)   
  }

  // Triggered when drag leaves area
  function handleDragLeave(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setIsDragging(false)   
  }

  // Triggered when file dropped
  function handleDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setIsDragging(false)   

    const files = e.dataTransfer.files
    if (files.length > 0) {
      uploadFile(files[0])   
    }
  }

  // Triggered when selecting file manually
  function handleFileInputChange(e: React.ChangeEvent<HTMLInputElement>) {

    const files = e.target.files
    if (files && files.length > 0) {
      uploadFile(files[0])
    }

    e.target.value = ""
  }

  function handleClick() {

    fileInputRef.current?.click()
  }

  return (
    <div className="w-full max-w-2xl mx-auto">
      {  }
      {  }
      
      {  }
      <input
        ref={fileInputRef}             
        type="file"
        accept=".pdf"                  
        onChange={handleFileInputChange}
        className="hidden"             
      />
      
      {  }
      <div
        onClick={handleClick}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`
          border-2 border-dashed rounded-xl p-16
          flex flex-col items-center justify-center
          cursor-pointer transition-all duration-200
          ${isDragging 
            ? "border-blue-400 bg-blue-950/30 scale-105" 
            : "border-gray-600 bg-gray-900 hover:border-gray-400"
          }
          ${isUploading ? "pointer-events-none opacity-60" : ""}
        `}

      >
        
        {  }
        <div className="mb-6 text-6xl">
          {isUploading ? "⏳" : isDragging ? "📂" : "📄"}
          {/* 
            If uploading: show hourglass
            If dragging: show open folder
            Otherwise: show document icon
          */}
        </div>
        
        {  }
        <p className="text-xl font-semibold text-white mb-2">
          {isUploading ? "Parsing your paper..." : "Drop your research paper here"}
        </p>
        
        <p className="text-gray-400 text-sm mb-6">
          {isUploading 
            ? "Extracting text and line numbers..." 
            : "or click to select a PDF file (max 50MB)"
          }
        </p>
        
        {  }
        {isUploading && (
          <div className="w-full max-w-xs">
            {  }
            <div className="w-full bg-gray-700 rounded-full h-2 mb-2">
              {  }
              <div
                className="bg-blue-500 h-2 rounded-full transition-all duration-300"
                style={{ width: `${uploadProgress}%` }}
                  
                  
                  
              />
            </div>
            <p className="text-center text-blue-400 text-sm">
              {uploadProgress}%
            </p>
          </div>
        )}
        
        {  }
        {!isUploading && (
          <button
            className="px-6 py-3 bg-blue-600 hover:bg-blue-500 
                       text-white rounded-lg font-medium 
                       transition-colors duration-200"
            onClick={(e) => {
              e.stopPropagation()
                
                
              handleClick()
            }}
          >
            Select PDF File
          </button>
        )}
      </div>
      
      {  }
      {error && (
        <div className="mt-4 p-4 bg-red-900/50 border border-red-500 rounded-lg">
          <p className="text-red-400 text-sm">
            ⚠️ {error}
          </p>
        </div>
      )}
    </div>
  )
}