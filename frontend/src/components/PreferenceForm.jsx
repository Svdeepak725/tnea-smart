import { useState } from 'react'
import BranchSelect from './BranchSelect.jsx'
import CommunitySelect from './CommunitySelect.jsx'
import DistrictSelect from './DistrictSelect.jsx'
import SeatMatrixUpload from './SeatMatrixUpload.jsx'

function PreferenceForm({
  options,
  uploadFile,
  uploadStatus,
  uploadProgress,
  uploadResult,
  uploadError,
  onFileSelect,
  onUploadRemove,
  isSubmitting,
  onSubmit,
}) {
  const [community, setCommunity] = useState('')
  const [districts, setDistricts] = useState([])
  const [branchCodes, setBranchCodes] = useState([])
  const [quotaConfirmation, setQuotaConfirmation] = useState('')
  const [validationError, setValidationError] = useState('')
  const isValidated = uploadResult?.validation?.valid === true
  const disabled = !isValidated || !options
  const needsQuotaConfirmation = uploadResult?.document.quota.status === 'confirmation_required'

  function handleSubmit(event) {
    event.preventDefault()
    setValidationError('')

    if (!isValidated || !uploadResult?.upload_id) {
      setValidationError('Upload and validate your TNEA seat matrix PDF before continuing.')
      return
    }
    if (needsQuotaConfirmation && !quotaConfirmation.trim()) {
      setValidationError('Confirm the quota shown on your PDF.')
      return
    }
    if (!community) {
      setValidationError('Choose your community category to continue.')
      return
    }
    if (districts.length === 0) {
      setValidationError('Select at least one preferred district.')
      return
    }
    if (branchCodes.length === 0) {
      setValidationError('Select at least one engineering branch.')
      return
    }

    onSubmit({
      upload_id: uploadResult.upload_id,
      community,
      preferred_districts: districts,
      preferred_branch_codes: branchCodes,
      all_branches: false,
      confirmed_quota: quotaConfirmation.trim() || undefined,
    })
  }

  return (
    <form className="preference-form" onSubmit={handleSubmit}>
      <SeatMatrixUpload
        file={uploadFile}
        status={uploadStatus}
        progress={uploadProgress}
        result={uploadResult}
        error={uploadError}
        onFileSelect={onFileSelect}
        onRemove={onUploadRemove}
      />

      {uploadResult && (
        <div className="confirmation-panel">
          <div className="confirmation-heading">
            <span className="section-kicker">DOCUMENT DETAILS</span>
            <p>Details are only marked as detected when identified in the PDF. Confirm anything we could not identify.</p>
          </div>
          <div className="confirmation-grid">
            {needsQuotaConfirmation ? (
              <div className="field">
                <label htmlFor="matrix-quota">Matrix quota <span className="required-mark">*</span></label>
                <input
                  id="matrix-quota"
                  className="confirmation-input"
                  type="text"
                  value={quotaConfirmation}
                  onChange={(event) => setQuotaConfirmation(event.target.value)}
                  placeholder="For example, General Academic"
                  maxLength={120}
                  required
                />
              </div>
            ) : (
              <div className="detected-detail">
                <span>Matrix quota</span>
                <strong>{uploadResult.document.quota.value}</strong>
                <small>Detected in uploaded PDF</small>
              </div>
            )}
          </div>
        </div>
      )}

      {options ? (
        <>
          <div className="form-grid">
            <CommunitySelect
              communities={options.communities}
              value={community}
              onChange={setCommunity}
              disabled={disabled}
            />
            <DistrictSelect
              districts={options.districts}
              selected={districts}
              onChange={setDistricts}
              disabled={disabled}
            />
          </div>
          <BranchSelect
            branches={options.branches}
            selected={branchCodes}
            onChange={setBranchCodes}
            disabled={disabled}
          />
          {validationError && <p className="validation-message" role="alert">{validationError}</p>}
          <div className="form-bottom">
            <p><span className="required-mark">*</span> Required fields</p>
            <button type="submit" className="primary-button" disabled={disabled || isSubmitting}>
              {isSubmitting ? <><span className="button-spinner" /> Finding your matches…</> : <>Generate recommendations <span aria-hidden="true">→</span></>}
            </button>
          </div>
        </>
      ) : (
        <div className="upload-gate-message">
          <span aria-hidden="true">⌁</span>
          <p>Upload and validate your PDF to load its communities, districts, and branch options.</p>
        </div>
      )}
    </form>
  )
}

export default PreferenceForm
