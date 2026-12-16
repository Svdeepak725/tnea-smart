import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
  headers: { 'Content-Type': 'application/json' },
  timeout: 20000,
})

export async function getOptions() {
  const { data } = await api.get('/api/options')
  return data
}

export async function uploadSeatMatrix(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await api.post('/api/upload-seat-matrix', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
    onUploadProgress: (event) => {
      if (event.total) onProgress(Math.round((event.loaded * 100) / event.total))
    },
  })
  return data
}

export async function deleteUploadSession(uploadId) {
  await api.delete(`/api/upload-seat-matrix/${encodeURIComponent(uploadId)}`)
}

export async function getRecommendations(preferences) {
  const { data } = await api.post('/api/recommendations', preferences)
  return data
}

export async function exportFinalChoicesPdf(payload) {
  const { data } = await api.post('/api/exports/pdf', payload, { responseType: 'blob', timeout: 120000 })
  return data
}

export async function exportFinalChoicesExcel(payload) {
  const { data } = await api.post('/api/exports/excel', payload, { responseType: 'blob', timeout: 120000 })
  return data
}

export function getApiErrorMessage(error) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (detail?.message) {
      const validationErrors = detail.validation?.errors
      return validationErrors?.length
        ? `${detail.message} ${validationErrors.join(' ')}`
        : detail.message
    }
    if (Array.isArray(detail)) {
      return detail.map((item) => item.msg).filter(Boolean).join(' ')
        || 'The server rejected the request. Check the uploaded PDF and try again.'
    }
    if (error.code === 'ECONNABORTED') return 'The request took too long. Please try again.'
    if (!error.response) return 'Could not reach the recommendation service. Check that the backend is running and try again.'
  }

  return error?.message || 'Something went wrong. Please try again.'
}
