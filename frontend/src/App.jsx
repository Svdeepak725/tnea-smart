import { useRef, useState } from 'react'
import Header from './components/Header.jsx'
import PreferenceForm from './components/PreferenceForm.jsx'
import RecommendationTable from './components/RecommendationTable.jsx'
import {
  deleteUploadSession,
  getApiErrorMessage,
  getRecommendations,
  uploadSeatMatrix,
} from './services/api.js'
import './App.css'

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024

function App() {
  const [uploadFile, setUploadFile] = useState(null)
  const [uploadStatus, setUploadStatus] = useState('idle')
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadResult, setUploadResult] = useState(null)
  const [uploadError, setUploadError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [recommendations, setRecommendations] = useState(null)
  const [requestError, setRequestError] = useState('')
  const uploadRequestRef = useRef(0)

  function releaseUploadSession(uploadId) {
    if (!uploadId) return
    deleteUploadSession(uploadId).catch((error) => {
      console.warn('Could not immediately release the previous upload session.', error)
    })
  }

  async function handleFileSelect(file) {
    const previousUploadId = uploadResult?.upload_id
    const requestId = ++uploadRequestRef.current
    setUploadFile(file)
    setUploadStatus('uploading')
    setUploadProgress(0)
    setUploadResult(null)
    setUploadError('')
    setRecommendations(null)
    setRequestError('')
    if (previousUploadId) releaseUploadSession(previousUploadId)

    const isPdf = file.name.toLowerCase().endsWith('.pdf')
      && (!file.type || file.type === 'application/pdf')
    if (!isPdf) {
      setUploadStatus('error')
      setUploadError('Choose a PDF file. The file contents will also be validated by the server.')
      return
    }
    if (file.size === 0) {
      setUploadStatus('error')
      setUploadError('The selected PDF is empty.')
      return
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setUploadStatus('error')
      setUploadError('The PDF exceeds the 25 MB upload limit.')
      return
    }

    try {
      const result = await uploadSeatMatrix(file, (progress) => {
        if (requestId !== uploadRequestRef.current) return
        setUploadProgress(progress)
        if (progress >= 100) setUploadStatus('processing')
      })
      if (requestId !== uploadRequestRef.current) {
        releaseUploadSession(result.upload_id)
        return
      }
      if (!result.validation?.valid || !result.options) {
        throw new Error('The uploaded PDF did not pass seat-matrix validation.')
      }
      setUploadResult(result)
      setUploadStatus('processed')
      setUploadProgress(100)
    } catch (error) {
      if (requestId === uploadRequestRef.current) {
        setUploadStatus('error')
        setUploadError(getApiErrorMessage(error))
      }
    }
  }

  function handleRemoveUpload() {
    uploadRequestRef.current += 1
    if (uploadResult?.upload_id) releaseUploadSession(uploadResult.upload_id)
    setUploadFile(null)
    setUploadStatus('idle')
    setUploadProgress(0)
    setUploadResult(null)
    setUploadError('')
    setRecommendations(null)
    setRequestError('')
  }

  async function handleGenerate(preferences) {
    setRequestError('')
    setRecommendations(null)
    setIsSubmitting(true)

    try {
      const response = await getRecommendations(preferences)
      setRecommendations(response)
    } catch (error) {
      setRequestError(getApiErrorMessage(error))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="app-shell">
      <Header />
      <main>
        <section className="hero-section">
          <div className="hero-copy">
            <span className="eyebrow"><span className="eyebrow-dot" /> TNEA ADMISSION PLANNER</span>
            <h1>Find the right path<br className="desktop-break" /> to your <span>engineering future.</span></h1>
            <p>Explore college and branch options tailored to your community, districts, and interests.</p>
            <div className="hero-proof">
              <span className="proof-icon" aria-hidden="true">✓</span>
              <span>Guidance built on the latest seat matrix data</span>
            </div>
          </div>
          <div className="hero-art" aria-hidden="true">
            <div className="orbit orbit-one" />
            <div className="orbit orbit-two" />
            <div className="hero-stat">
              <span className="stat-icon">↗</span>
              <span className="stat-caption">YOUR NEXT STEP</span>
              <strong>Starts here.</strong>
              <span className="stat-rule" />
              <span className="stat-foot">Make your choices with clarity.</span>
            </div>
            <span className="art-spark spark-one">✦</span>
            <span className="art-spark spark-two">✳</span>
          </div>
        </section>

        <section className="workspace-section" id="planner" aria-label="College recommendation planner">
          <div className="section-heading">
            <div>
              <span className="section-kicker">YOUR PREFERENCES</span>
              <h2>Build your shortlist</h2>
            </div>
            <span className="step-indicator"><span>01</span> / 02</span>
          </div>
          <p className="section-intro">Tell us what matters to you. We’ll find matching colleges from the TNEA seat matrix.</p>

          <PreferenceForm
            key={uploadResult?.upload_id || 'no-upload'}
            options={uploadResult?.options || null}
            uploadFile={uploadFile}
            uploadStatus={uploadStatus}
            uploadProgress={uploadProgress}
            uploadResult={uploadResult}
            uploadError={uploadError}
            onFileSelect={handleFileSelect}
            onUploadRemove={handleRemoveUpload}
            isSubmitting={isSubmitting}
            onSubmit={handleGenerate}
          />

          {requestError && (
            <div className="alert alert-error request-alert" role="alert">
              <span className="alert-symbol">!</span>
              <div><strong>We couldn’t generate recommendations</strong><span>{requestError}</span></div>
            </div>
          )}
        </section>

        <section className="results-section" aria-live="polite">
          {recommendations ? (
            <RecommendationTable result={recommendations} />
          ) : (
            <div className="results-placeholder">
              <div className="placeholder-icon" aria-hidden="true">
                <svg viewBox="0 0 48 48" fill="none">
                  <rect x="7" y="9" width="34" height="30" rx="5" stroke="currentColor" strokeWidth="1.7" />
                  <path d="M15 18h18M15 24h11M15 30h6" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
                  <circle cx="35" cy="33" r="7" fill="var(--surface)" stroke="currentColor" strokeWidth="1.7" />
                  <path d="m33 33 1.4 1.4L37 32" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </div>
              <div>
                <span className="section-kicker">YOUR RESULTS</span>
                <h2>Your shortlist will appear here</h2>
                <p>Choose your preferences above, then generate recommendations to see matching colleges.</p>
              </div>
              <span className="step-indicator"><span>02</span> / 02</span>
            </div>
          )}
        </section>
      </main>
      <footer className="site-footer">
        <span>© TNEA SmartPath</span>
        <span>Designed to help you choose with confidence.</span>
      </footer>
    </div>
  )
}

export default App
