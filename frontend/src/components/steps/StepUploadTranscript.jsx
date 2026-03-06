import { useState, useRef } from 'react'
import { uploadTranscript } from '../../api/mockApi'
import { Upload, FileText } from 'lucide-react'

const ACCEPTED = '.pdf,.docx,.png,.jpeg,.jpg'

export default function StepUploadTranscript({ planData, onNext, onBack }) {
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploaded, setUploaded] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [transcript, setTranscript] = useState(null)
  const inputRef = useRef(null)

  const handleFile = (f) => {
    if (!f) return
    setFile(f)
    setUploaded(false)
    setTranscript(null)
  }

  const handleUpload = async () => {
    if (!file) return
    setUploading(true)
    try {
      const result = await uploadTranscript('plan-temp', file)
      setTranscript(result.transcript)
      setUploaded(true)
    } finally {
      setUploading(false)
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    const f = e.dataTransfer.files[0]
    if (f) handleFile(f)
  }

  return (
    <div className="w-full max-w-md bg-neutral-900 rounded-2xl p-8 border border-neutral-800">
      <h2 className="text-sm font-semibold text-neutral-400 uppercase tracking-widest mb-1 text-center">
        Upload Your Transcript
      </h2>
      <p className="text-xs text-neutral-500 text-center mb-6">
        — or{' '}
        <button
          onClick={() => onNext({ semesters: [] })}
          className="text-blue-400 hover:text-blue-300 underline transition-colors"
        >
          add courses manually
        </button>
      </p>

      {/* drop zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`relative flex flex-col items-center justify-center gap-3 border-2 border-dashed rounded-xl p-10 cursor-pointer transition-colors ${
          dragging
            ? 'border-blue-500 bg-blue-950/20'
            : 'border-neutral-700 hover:border-neutral-500 bg-neutral-800/50'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED}
          className="hidden"
          onChange={(e) => handleFile(e.target.files[0])}
        />
        {/* upload icon */}
        <div className="w-12 h-12 rounded-full border-2 border-neutral-600 flex items-center justify-center text-neutral-400">
          <Upload size={22} strokeWidth={1.8} />
        </div>
        <p className="text-sm text-neutral-300 font-medium">
          Drag and drop files or browse
        </p>
        <p className="text-xs text-neutral-500">
          Supported formats: PDF, DOCX, PNG, JPEG
        </p>
      </div>

      {/* selected file */}
      {file && (
        <div className="mt-4 flex items-center justify-between bg-neutral-800 rounded-lg px-4 py-3 border border-neutral-700">
          <div className="flex items-center gap-3">
            <FileText size={16} strokeWidth={2} className="text-blue-400 shrink-0" />
            <span className="text-sm text-neutral-300 truncate max-w-[180px]">
              {file.name}
            </span>
          </div>
          <div className="flex items-center gap-3">
            {uploaded ? (
              <span className="text-xs text-green-400 font-medium">uploaded</span>
            ) : (
              <button
                onClick={handleUpload}
                disabled={uploading}
                className="text-xs bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white px-3 py-1 rounded-full transition-colors"
              >
                {uploading ? 'Uploading…' : 'Upload'}
              </button>
            )}
            <button
              onClick={() => { setFile(null); setUploaded(false); setTranscript(null) }}
              className="text-neutral-500 hover:text-red-400 transition-colors text-lg leading-none"
            >
              &times;
            </button>
          </div>
        </div>
      )}

      <div className="flex justify-between mt-8">
        <button
          onClick={onBack}
          className="text-sm text-neutral-500 hover:text-neutral-300 transition-colors"
        >
          ← Back
        </button>
        <button
          onClick={() => onNext(transcript)}
          disabled={!uploaded || !transcript}
          className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white text-sm font-semibold rounded-full transition-colors"
        >
          Proceed
        </button>
      </div>
    </div>
  )
}
