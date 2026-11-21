import { useState } from 'react'

export default function NavBar({ page, onNavigate, user, onLogout, onSearch }) {
  const [query, setQuery] = useState('')
  function submit(event) { event.preventDefault(); if (query.trim()) onSearch(query.trim()) }
  return (
    <header className="nav-shell">
      <nav className="nav container" aria-label="Main navigation">
        <button className="brand" onClick={() => onNavigate('home')}>misoal<span>.</span></button>
        <div className="nav-links">
          <button className={page === 'home' ? 'active' : ''} onClick={() => onNavigate('home')}>Home</button>
          <button className={page === 'explore' ? 'active' : ''} onClick={() => onNavigate('explore')}>Explore</button>
          <button className={page === 'profile' ? 'active' : ''} onClick={() => onNavigate(user ? 'profile' : 'login')}>{user ? 'Profile' : 'Log in'}</button>
        </div>
        <form className="search" aria-label="Search Misoal" onSubmit={submit}><span>⌕</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search people" /></form>
        {user && <button className="nav-account" onClick={onLogout}>Log out</button>}
      </nav>
    </header>
  )
}
