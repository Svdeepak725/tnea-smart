
import axios from 'axios'

// Backend URL from .env.production or .env
// Backend URL
const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'https://tnea-smart.onrender.com'

// Axios instance
const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
})
// ==========================================
// 1. GET OPTIONS
// ==========================================

// Deprecated: The updated backend returns options
// directly from uploadSeatMatrix().
// Do not call this when the app initially loads.
export async function getOptions() {
  const { data } = await api.get('/api/options')
  return data
}

// ==========================================
// 2. UPLOAD SEAT MATRIX PDF
// ==========================================

export async function uploadSeatMatrix(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)

  const { data } = await api.post(
    '/api/upload-seat-matrix',
    formData,
    {
      timeout: 120000,

      onUploadProgress: (event) => {
        if (event.total && onProgress) {
          onProgress(
            Math.round((event.loaded * 100) / event.total)
          )
        }
      },
    }
  )

  return data
}

// ==========================================
// 3. DELETE UPLOAD SESSION
// ==========================================

export async function deleteUploadSession(uploadId) {
  const { data } = await api.delete(
    `/api/upload-seat-matrix/${encodeURIComponent(uploadId)}`
  )

  return data
}

// ==========================================
// 4. GENERATE RECOMMENDATIONS
// ==========================================

export async function getRecommendations(preferences) {
  const { data } = await api.post(
    '/api/recommendations',
    preferences
  )

  return data
}

// ==========================================
// 5. EXPORT FINAL CHOICES AS PDF
// ==========================================

export async function exportFinalChoicesPdf(payload) {
  const { data } = await api.post(
    '/api/exports/pdf',
    payload,
    {
      responseType: 'blob',
      timeout: 120000,
    }
  )

  return data
}

// ==========================================
// 6. EXPORT FINAL CHOICES AS EXCEL
// ==========================================

export async function exportFinalChoicesExcel(payload) {
  const { data } = await api.post(
    '/api/exports/excel',
    payload,
    {
      responseType: 'blob',
      timeout: 120000,
    }
  )

  return data
}

// ==========================================
// 7. API ERROR HANDLING
// ==========================================

export function getApiErrorMessage(error) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail

    if (typeof detail === 'string') {
      return detail
    }

    if (detail?.message) {
      const validationErrors = detail.validation?.errors

      return validationErrors?.length
        ? `${detail.message} ${validationErrors.join(' ')}`
        : detail.message
    }

    if (Array.isArray(detail)) {
      return (
        detail
          .map((item) => item.msg)
          .filter(Boolean)
          .join(' ') ||
        'The server rejected the request. Check the uploaded PDF and try again.'
      )
    }

    if (error.code === 'ECONNABORTED') {
      return 'The request took too long. Please try again.'
    }

    if (!error.response) {
      return 'Could not reach the recommendation service. Check your internet connection and try again.'
    }

    return `Server error (${error.response.status}). Please try again.`
  }

  return error?.message || 'Something went wrong. Please try again.'
}

// ==========================================
// 8. EXPORT API INSTANCE
// ==========================================

export default api
