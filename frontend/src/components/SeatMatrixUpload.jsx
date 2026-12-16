import { useRef, useState } from 'react'

function formatFileSize(size) {
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

function ContextStatus({ label, context }) {
  const detected = context?.status === 'detected'
  return (
    <div className={`context-status ${detected ? 'context-detected' : 'context-pending'}`}>
      <span className="context-indicator" aria-hidden="true">{detected ? '✓' : '?'}</span>
      <span><strong>{label}</strong><small>{detected ? context.value : 'Student confirmation required'}</small></span>
    </div>
  )
}

function SeatMatrixUpload({
  file,
  status,
  progress,
  result,
  error,
  onFileSelect,
  onRemove,
}) {
  const inputRef = useRef(null)
  const [isDragging, setIsDragging] = useState(false)

  function chooseFile(event) {
    const selected = event.target.files?.[0]
    if (selected) onFileSelect(selected)
    event.target.value = ''
  }

  function dropFile(event) {
    event.preventDefault()
    setIsDragging(false)
    const selected = event.dataTransfer.files?.[0]
    if (selected) onFileSelect(selected)
  }

  const isBusy = status === 'uploading' || status === 'processing'

  return (
    <section className="upload-section" aria-labelledby="upload-heading">
      <div className="upload-heading-row">
        <div>
          <h3 id="upload-heading" className="upload-heading">Your TNEA seat matrix <span className="required-mark">*</span></h3>
          <p>Upload the PDF you want to use for these recommendations.</p>
        </div>
        <span className="upload-limit">PDF · up to 25 MB</span>
      </div>

      <div
        className={`upload-dropzone ${isDragging ? 'upload-dragging' : ''} ${result ? 'upload-complete' : ''} ${error ? 'upload-failed' : ''}`}
        onDragOver={(event) => { event.preventDefault(); setIsDragging(true) }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setIsDragging(false)
        }}
        onDrop={dropFile}
      >
        <input
          ref={inputRef}
          className="file-input-hidden"
          type="file"
          accept="application/pdf,.pdf"
          onChange={chooseFile}
          aria-label="Choose TNEA seat matrix PDF"
        />
        {!file ? (
          <div className="upload-prompt">
            <span className="upload-symbol" aria-hidden="true">
              <svg viewBox="0 0 32 32" fill="none"><path d="M16 21V7m0 0-5 5m5-5 5 5M7 19v6a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-6" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </span>
            <div className="upload-prompt-copy">
              <strong>Drop your PDF here <span>or</span> browse files</strong>
              <span>We extract seat counts and validate the uploaded matrix before recommendations.</span>
            </div>
            <button type="button" className="browse-button" onClick={() => inputRef.current?.click()}>Browse PDF</button>
          </div>
        ) : (
          <div className="upload-file-row">
            <span className="pdf-file-icon" aria-hidden="true">PDF</span>
            <span className="upload-file-info">
              <strong title={file.name}>{file.name}</strong>
              <small>{formatFileSize(file.size)}{isBusy ? ` · ${status === 'processing' ? 'Extracting and validating…' : `${progress}% uploaded`}` : ''}</small>
            </span>
            {result && <span className="file-valid-badge"><span /> Matrix validated</span>}
            {!isBusy && (
              <button type="button" className="upload-action" onClick={() => inputRef.current?.click()}>Replace</button>
            )}
            <button type="button" className="remove-file-button" onClick={onRemove} aria-label="Remove uploaded PDF" disabled={isBusy}>×</button>
          </div>
        )}

        {isBusy && (
          <div className={`upload-progress ${status === 'processing' ? 'progress-indeterminate' : ''}`} role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow={status === 'processing' ? undefined : progress}>
            <span style={status === 'processing' ? undefined : { width: `${progress}%` }} />
          </div>
        )}
      </div>

      {error && <p className="upload-error" role="alert"><span aria-hidden="true">!</span>{error}</p>}

      {result && (
        <div className="upload-summary">
          <div className="upload-summary-heading">
            <div><span className="validation-check">✓</span><strong>PDF processed and validated</strong></div>
          </div>
          <div className="document-info-grid">
            <div className="document-meta-item"><span>PDF filename</span><strong title={file?.name}>{file?.name}</strong></div>
            <div className="document-meta-item"><span>File size</span><strong>{formatFileSize(file?.size || 0)}</strong></div>
            <ContextStatus label="Matrix quota" context={result.document.quota} />
          </div>
        </div>
      )}
    </section>
  )
}

export default SeatMatrixUpload
