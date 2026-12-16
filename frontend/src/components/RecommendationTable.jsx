import { useMemo, useState } from 'react'
import { DndContext, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors } from '@dnd-kit/core'
import { SortableContext, arrayMove, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { exportFinalChoicesExcel, exportFinalChoicesPdf } from '../services/api.js'

function SortableChoice({ item, index, disabled }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: item._choiceId, disabled })
  return (
    <div ref={setNodeRef} className={`choice-row ${isDragging ? 'choice-row-dragging' : ''}`} style={{ transform: CSS.Transform.toString(transform), transition }} role="row">
      <div className="choice-priority" role="cell"><span className="priority-pill">{String(index + 1).padStart(2, '0')}</span></div>
      <div className="choice-college" role="cell"><strong>{item.college_name}</strong><small>College code {item.college_code}</small></div>
      <div className="choice-branch" role="cell"><strong>{item.branch_name}</strong><small>Branch code {item.branch_code}</small></div>
      <div className="choice-district" role="cell"><span>{item.district || '—'}</span></div>
      <div className="choice-seats" role="cell"><strong>{item.available_community_seats ?? 0}</strong></div>
      <button type="button" className="drag-handle" aria-label={`Reorder ${item.college_name}, ${item.branch_name}`} title="Drag to reorder" {...attributes} {...listeners}>
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="7" cy="5" r="1.2"/><circle cx="13" cy="5" r="1.2"/><circle cx="7" cy="10" r="1.2"/><circle cx="13" cy="10" r="1.2"/><circle cx="7" cy="15" r="1.2"/><circle cx="13" cy="15" r="1.2"/></svg>
      </button>
    </div>
  )
}

function contextValue(context) {
  return context?.confirmed_value || context?.value || 'Not specified'
}

function saveDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function RecommendationTable({ result }) {
  const original = useMemo(() => (Array.isArray(result.recommendations) ? result.recommendations : []).map((item, index) => ({ ...item, priority: index + 1, _choiceId: `${index}-${item.college_code}-${item.branch_code}` })), [result])
  const [choices, setChoices] = useState(original)
  const [isExporting, setIsExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }), useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }))
  const uniqueColleges = new Set(original.map((item) => item.college_code)).size
  const uniqueBranches = new Set(original.map((item) => item.branch_code)).size
  const selectedCommunitySeats = original.reduce((sum, item) => sum + (Number(item.available_community_seats) || 0), 0)

  function handleDragEnd({ active, over }) {
    if (over && active.id !== over.id) {
      setChoices((items) => arrayMove(items, items.findIndex((item) => item._choiceId === active.id), items.findIndex((item) => item._choiceId === over.id)).map((item, index) => ({ ...item, priority: index + 1 })))
    }
  }

  function makeExportPayload() {
    return {
      upload_id: result.upload_id,
      community: result.community,
      selected_districts: result.selected_districts,
      selected_branch_codes: result.selected_branch_codes,
      choices: choices.map(({ college_code, branch_code }) => ({ college_code, branch_code })),
      counselling_stage: contextValue(result.counselling_stage),
      matrix_quota: contextValue(result.quota),
    }
  }

  async function downloadChoices(format) {
    setExportError('')
    setIsExporting(true)
    try {
      const payload = makeExportPayload()
      const blob = format === 'pdf'
        ? await exportFinalChoicesPdf(payload)
        : await exportFinalChoicesExcel(payload)
      saveDownload(blob, format === 'pdf' ? 'tnea-smartpath-final-choices.pdf' : 'tnea-smartpath-final-choices.xlsx')
    } catch (error) {
      let message = error?.message || 'The file could not be generated. Please try again.'
      if (error?.response?.data instanceof Blob) {
        try {
          const body = await error.response.data.text()
          message = JSON.parse(body)?.detail || message
        } catch { /* Keep the fallback message for non-JSON errors. */ }
      }
      setExportError(message)
    } finally {
      setIsExporting(false)
    }
  }

  function resetOrder() {
    setChoices(original)
    setExportError('')
  }

  return (
    <div className="recommendation-results">
      <div className="results-title-row">
        <div><span className="section-kicker">YOUR RESULTS</span><h2>Recommended colleges</h2><p className="results-subtitle">Drag choices into the order you prefer.</p></div>
        <span className="results-badge"><span /> Recommendations ready</span>
      </div>
      <div className="metric-grid">
        <article className="metric-card"><span className="metric-label">MATCHING OPTIONS</span><strong>{result.total_recommendations ?? original.length}</strong><span className="metric-detail">college and branch combinations</span></article>
        <article className="metric-card"><span className="metric-label">UNIQUE COLLEGES</span><strong>{uniqueColleges}</strong><span className="metric-detail">distinct institutions</span></article>
        <article className="metric-card"><span className="metric-label">UNIQUE BRANCHES</span><strong>{uniqueBranches}</strong><span className="metric-detail">distinct engineering courses</span></article>
        <article className="metric-card"><span className="metric-label">COMMUNITY SEATS</span><strong>{selectedCommunitySeats.toLocaleString()}</strong><span className="metric-detail">total across these options</span></article>
      </div>
      {choices.length ? (
        <div className="table-card">
          <div className="table-heading"><div><strong>Your choice order</strong><span>Priorities update as you rearrange rows.</span></div><span className="row-count">{choices.length} results</span></div>
          <div className="choice-table" role="table" aria-label="Reorder recommended college choices">
            <div className="choice-header" role="row"><span>Priority</span><span>College</span><span>Branch</span><span>District</span><span>{result.community || 'Community'} seats</span><span aria-label="Reorder" /></div>
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
              <SortableContext items={choices.map((item) => item._choiceId)} strategy={verticalListSortingStrategy}>
                {choices.map((item, index) => <SortableChoice key={item._choiceId} item={item} index={index} disabled={isExporting} />)}
              </SortableContext>
            </DndContext>
          </div>
          {exportError && <p className="export-error" role="alert">{exportError}</p>}
          <div className="choice-actions">
            <button type="button" className="secondary-button" onClick={resetOrder} disabled={isExporting}>Reset Original Order</button>
            <button type="button" className="secondary-button" onClick={() => downloadChoices('excel')} disabled={isExporting}>{isExporting ? 'Preparing…' : 'Download Excel'}</button>
            <button type="button" className="primary-button" onClick={() => downloadChoices('pdf')} disabled={isExporting}>{isExporting ? 'Preparing…' : 'Download Final Choices PDF'}</button>
          </div>
          <p className="admission-note">Seat availability reflects the uploaded matrix. It is not a guaranteed admission probability.</p>
        </div>
      ) : <div className="empty-results"><strong>No matching colleges found</strong><p>Try selecting more districts or branches to broaden your search.</p></div>}
    </div>
  )
}

export default RecommendationTable
