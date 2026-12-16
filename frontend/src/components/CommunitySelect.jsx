function CommunitySelect({ communities, value, onChange, disabled }) {
  return (
    <div className="field">
      <label htmlFor="community">Community category <span className="required-mark">*</span></label>
      <span className="field-hint">Choose your counselling community</span>
      <div className="select-wrap">
        <select
          id="community"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          disabled={disabled}
          required
        >
          <option value="">Select community</option>
          {communities.map((community) => (
            <option key={community} value={community}>{community}</option>
          ))}
        </select>
        <span className="select-chevron" aria-hidden="true">⌄</span>
      </div>
    </div>
  )
}

export default CommunitySelect
