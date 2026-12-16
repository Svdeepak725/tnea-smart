import { useEffect, useMemo, useRef, useState } from 'react'

function BranchSelect({ branches, selected, onChange, disabled }) {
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
    () => branches.filter((branch) => (
      `${branch.branch_code} ${branch.branch_name}`.toLocaleLowerCase().includes(query)
    )),
    [branches, query],
  )

  function toggleBranch(code) {
    onChange(selected.includes(code)
      ? selected.filter((item) => item !== code)
      : [...selected, code])
  }

  function selectAll() {
    onChange(branches.map((branch) => branch.branch_code))
  }

  return (
    <div className="field">
      <div className="field-label-row">
        <div>
          <label htmlFor="branch-search">Preferred engineering branches <span className="required-mark">*</span></label>
          <span className="field-hint">Search by branch name or code</span>
        </div>
        <div className="selection-actions">
          <button type="button" className="text-button" onClick={selectAll} disabled={disabled || selected.length === branches.length}>Select all</button>
          <span aria-hidden="true">·</span>
          <button type="button" className="text-button" onClick={() => onChange([])} disabled={disabled || selected.length === 0}>Clear all</button>
        </div>
      </div>
      <div ref={rootRef} className={`multi-select branch-select ${disabled ? 'is-disabled' : ''} ${open ? 'is-open' : ''}`}>
        <div className="search-control">
          <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.7" cy="8.7" r="5.6" /><path d="m13 13 4 4" /></svg>
          <input
            id="branch-search"
            type="search"
            placeholder={disabled ? 'Loading branches…' : selected.length ? 'Add or search branches' : 'Choose branches'}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onFocus={() => setOpen(true)}
            disabled={disabled}
            autoComplete="off"
            aria-label="Search engineering branches"
          />
          <span className="result-count">{selected.length ? `${selected.length} selected` : `${branches.length} available`}</span>
        </div>
        {open && <div className="option-list" role="listbox" aria-label="Available engineering branches" aria-multiselectable="true">
          {filtered.length ? filtered.map((branch) => {
            const checked = selected.includes(branch.branch_code)
            return (
              <button
                type="button"
                role="option"
                aria-selected={checked}
                className={`option-row branch-option ${checked ? 'option-selected' : ''}`}
                key={branch.branch_code}
                onClick={() => toggleBranch(branch.branch_code)}
                disabled={disabled}
              >
                <span className={`checkbox-mark ${checked ? 'checked' : ''}`} aria-hidden="true">{checked ? '✓' : ''}</span>
                <span className="branch-option-copy"><strong>{branch.branch_name}</strong><span>{branch.branch_code}</span></span>
              </button>
            )
          }) : <p className="no-options">No branches match “{search}”.</p>}
        </div>}
      </div>
      <div className="chips" aria-label="Selected branches">
        {selected.map((code) => {
          const branch = branches.find((item) => item.branch_code === code)
          if (!branch) return null
          return (
            <button type="button" className="chip" key={code} onClick={() => toggleBranch(code)} aria-label={`Remove ${branch.branch_name}`}>
              {branch.branch_name}<span aria-hidden="true">×</span>
            </button>
          )
        })}
        {selected.length === 0 && <span className="selection-hint">Your selected branches will appear here</span>}
      </div>
    </div>
  )
}

export default BranchSelect
