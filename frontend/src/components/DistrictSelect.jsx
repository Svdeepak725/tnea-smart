import { useEffect, useMemo, useRef, useState } from 'react'

function DistrictSelect({ districts, selected, onChange, disabled }) {
  const [search, setSearch] = useState('')
  const [open, setOpen] = useState(false)
  const rootRef = useRef(null)
  useEffect(() => {
    function closeOutside(event) { if (!rootRef.current?.contains(event.target)) setOpen(false) }
    document.addEventListener('mousedown', closeOutside)
    return () => document.removeEventListener('mousedown', closeOutside)
  }, [])
  const query = search.trim().toLocaleLowerCase()
  const filtered = useMemo(
    () => districts.filter((district) => district.toLocaleLowerCase().includes(query)),
    [districts, query],
  )

  function toggleDistrict(district) {
    onChange(selected.includes(district)
      ? selected.filter((item) => item !== district)
      : [...selected, district])
  }

  return (
    <div className="field">
      <label htmlFor="district-search">Preferred districts <span className="required-mark">*</span></label>
      <span className="field-hint">Select one or more areas that work for you</span>
      <div ref={rootRef} className={`multi-select ${disabled ? 'is-disabled' : ''} ${open ? 'is-open' : ''}`}>
        <div className="search-control">
          <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.7" cy="8.7" r="5.6" /><path d="m13 13 4 4" /></svg>
          <input
            id="district-search"
            type="search"
            placeholder={disabled ? 'Loading districts…' : selected.length ? 'Add or search districts' : 'Choose districts'}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onFocus={() => setOpen(true)}
            disabled={disabled}
            autoComplete="off"
            aria-label="Search districts"
          />
          <span className="result-count">{selected.length ? `${selected.length} selected` : `${districts.length} available`}</span>
        </div>
        <div className="multi-select-actions"><button type="button" onClick={() => onChange(districts)} disabled={disabled}>Select all</button><button type="button" onClick={() => onChange([])} disabled={disabled}>Clear all</button></div>
        {open && <div className="option-list" role="listbox" aria-label="Available districts" aria-multiselectable="true">
          {filtered.length ? filtered.map((district) => {
            const checked = selected.includes(district)
            return (
              <button
                type="button"
                role="option"
                aria-selected={checked}
                className={`option-row ${checked ? 'option-selected' : ''}`}
                key={district}
                onClick={() => toggleDistrict(district)}
                disabled={disabled}
              >
                <span className={`checkbox-mark ${checked ? 'checked' : ''}`} aria-hidden="true">{checked ? '✓' : ''}</span>
                <span>{district}</span>
              </button>
            )
          }) : <p className="no-options">No districts match “{search}”.</p>}
        </div>}
      </div>
      <div className="chips" aria-label="Selected districts">
        {selected.map((district) => (
          <button type="button" className="chip" key={district} onClick={() => toggleDistrict(district)} aria-label={`Remove ${district}`}>
            {district}<span aria-hidden="true">×</span>
          </button>
        ))}
        {selected.length === 0 && <span className="selection-hint">Your selected districts will appear here</span>}
      </div>
    </div>
  )
}

export default DistrictSelect
