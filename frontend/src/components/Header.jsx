function Header() {
  return (
    <header className="site-header">
      <a className="brand" href="/" aria-label="TNEA SmartPath home">
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none">
            <path d="M5 24.5 12.2 7h3.5L23 24.5M9 17h10" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M20.5 8.5h6M23.5 5.5v6" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" />
          </svg>
        </span>
        <span className="brand-name">TNEA <strong>SmartPath</strong></span>
      </a>
      <nav className="header-nav" aria-label="Main navigation">
        <a className="nav-active" href="#planner">Planner</a>
      </nav>
      <a className="header-help" href="#planner">Start planning <span aria-hidden="true">→</span></a>
    </header>
  )
}

export default Header
