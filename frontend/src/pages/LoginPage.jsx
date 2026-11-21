import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import PublicCollageGrid from '../components/PublicCollageGrid'

const inputStyle = {
  boxSizing: 'border-box',
  width: '100%',
  minHeight: '2.8rem',
  padding: '0.7rem 0.75rem',
  border: '1px solid var(--hairline)',
  color: 'var(--ink-dark)',
  background: 'var(--sheet-white)',
  font: '14px "Space Mono", monospace',
}

const labelStyle = {
  display: 'grid',
  gap: '0.45rem',
  marginTop: '1rem',
  color: 'var(--ink-dark)',
  font: '12px "Space Mono", monospace',
}

export default function LoginPage({ onSuccess, initialError = '' }) {
  const { login, register } = useAuth()
  const [mode, setMode] = useState('signin')
  const [visibility, setVisibility] = useState('public')
  const [form, setForm] = useState({ name: '', username: '', identifier: '', email: '', password: '' })
  const [error, setError] = useState(initialError)
  const [saving, setSaving] = useState(false)
  const isSignup = mode === 'signup'

  useEffect(() => {
    if (initialError) setError(initialError)
  }, [initialError])

  function update(field) {
    return (event) => setForm((current) => ({ ...current, [field]: event.target.value }))
  }

  function chooseMode(nextMode) {
    setMode(nextMode)
    setError('')
  }

  async function submit(event) {
    event.preventDefault()
    setError('')

    const username = form.username.trim()
    if (isSignup && !/^[A-Za-z0-9_.-]{3,80}$/.test(username)) {
      setError('Use a handle with 3–80 letters, numbers, dots, underscores, or hyphens.')
      return
    }
    if (isSignup && !form.name.trim()) {
      setError('Enter your name to create an account.')
      return
    }
    if (isSignup && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      setError('Enter a valid email address.')
      return
    }
    if (!isSignup && !form.identifier.trim()) {
      setError('Enter your email or handle.')
      return
    }
    if (!form.password || (isSignup && form.password.length < 12)) {
      setError(isSignup ? 'Choose a password with at least 12 characters.' : 'Enter your password.')
      return
    }

    setSaving(true)
    try {
      if (isSignup) {
        await register({
          name: form.name.trim(),
          username,
          email: form.email.trim(),
          password: form.password,
          is_private: visibility === 'private',
        })
      } else {
        await login({ identifier: form.identifier.trim(), password: form.password })
      }
      onSuccess?.()
    } catch (requestError) {
      setError(requestError.message || 'We could not complete that request. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <main className="vintage-zine-page">
      <div className="vintage-zine-login-shell">
        <section aria-label="Misoal public archive">
          <p className="vintage-zine-metadata" style={{ margin: '0 0 0.8rem' }}>
            AN INDEPENDENT STYLE JOURNAL
          </p>
          <h1 className="vintage-zine-masthead">misoal</h1>
          <p
            style={{
              margin: '1rem 0 2rem',
              color: 'var(--ink-muted)',
              fontFamily: '"Playfair Display", Georgia, serif',
              fontSize: '1.15rem',
              fontStyle: 'italic',
            }}
          >
            Fashion &amp; Visual Archive · Vol. 01
          </p>
          <PublicCollageGrid />
        </section>

        <section className="vintage-zine-auth-box" aria-label="Account access">
          <div className="vintage-zine-tabs" role="tablist" aria-label="Account access options">
            <button
              id="signin-tab"
              type="button"
              role="tab"
              aria-selected={!isSignup}
              aria-controls="auth-form-panel"
              onClick={() => chooseMode('signin')}
            >
              SIGN IN
            </button>
            <button
              id="signup-tab"
              type="button"
              role="tab"
              aria-selected={isSignup}
              aria-controls="auth-form-panel"
              onClick={() => chooseMode('signup')}
            >
              CREATE ACCOUNT
            </button>
          </div>

          <div id="auth-form-panel" role="tabpanel" aria-labelledby={isSignup ? 'signup-tab' : 'signin-tab'}>
            <p className="vintage-zine-metadata" style={{ margin: '1.4rem 0 0.35rem' }}>
              {isSignup ? 'YOUR PAGE, YOUR POINT OF VIEW' : 'WELCOME BACK'}
            </p>
            <h2
              style={{
                margin: 0,
                color: 'var(--ink-dark)',
                fontFamily: '"Playfair Display", Georgia, serif',
                fontSize: '2rem',
                fontWeight: 500,
              }}
            >
              {isSignup ? 'Create an account' : 'Sign in to Misoal'}
            </h2>

            <form onSubmit={submit} noValidate>
              {isSignup && (
                <>
                  <label style={labelStyle} htmlFor="account-name">
                    Name
                    <input
                      id="account-name"
                      autoComplete="name"
                      maxLength={120}
                      required
                      value={form.name}
                      onChange={update('name')}
                      style={inputStyle}
                    />
                  </label>
                  <label style={labelStyle} htmlFor="account-handle">
                    Handle
                    <input
                      id="account-handle"
                      autoComplete="username"
                      minLength={3}
                      maxLength={80}
                      pattern="[A-Za-z0-9_.-]+"
                      required
                      value={form.username}
                      onChange={update('username')}
                      style={inputStyle}
                    />
                  </label>
                  <label style={labelStyle} htmlFor="account-email">
                    Email
                    <input
                      id="account-email"
                      type="email"
                      autoComplete="email"
                      maxLength={255}
                      required
                      value={form.email}
                      onChange={update('email')}
                      style={inputStyle}
                    />
                  </label>
                  <fieldset
                    style={{
                      display: 'flex',
                      gap: '0.75rem',
                      margin: '1.2rem 0 0',
                      padding: 0,
                      border: 0,
                    }}
                  >
                    <legend style={{ ...labelStyle, marginTop: 0, marginBottom: '0.55rem' }}>
                      Account visibility
                    </legend>
                    {['public', 'private'].map((option) => (
                      <label
                        key={option}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.4rem',
                          color: 'var(--ink-dark)',
                          font: '12px "Space Mono", monospace',
                          textTransform: 'capitalize',
                        }}
                      >
                        <input
                          type="radio"
                          name="account-visibility"
                          value={option}
                          checked={visibility === option}
                          onChange={() => setVisibility(option)}
                        />
                        {option === 'public' ? 'Public' : 'Private'}
                      </label>
                    ))}
                  </fieldset>
                  <p className="vintage-zine-metadata" style={{ margin: '0.6rem 0 0' }}>
                    Private accounts never appear in the public collage.
                  </p>
                </>
              )}

              {!isSignup && (
                <label style={labelStyle} htmlFor="signin-identifier">
                  Email or handle
                  <input
                    id="signin-identifier"
                    autoComplete="username"
                    maxLength={255}
                    required
                    value={form.identifier}
                    onChange={update('identifier')}
                    style={inputStyle}
                  />
                </label>
              )}

              <label style={labelStyle} htmlFor="account-password">
                Password
                <input
                  id="account-password"
                  type="password"
                  autoComplete={isSignup ? 'new-password' : 'current-password'}
                  minLength={isSignup ? 12 : undefined}
                  maxLength={128}
                  required
                  value={form.password}
                  onChange={update('password')}
                  style={inputStyle}
                />
              </label>

              {error && (
                <p role="alert" style={{ margin: '1rem 0 0', color: '#9c4638', fontSize: '0.85rem' }}>
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={saving}
                style={{
                  width: '100%',
                  marginTop: '1.5rem',
                  padding: '0.85rem 1rem',
                  border: '1px solid var(--ink-dark)',
                  color: 'var(--sheet-white)',
                  background: 'var(--ink-dark)',
                  fontFamily: 'Oswald, Impact, sans-serif',
                  fontSize: '0.95rem',
                  letterSpacing: '0.12em',
                  textTransform: 'uppercase',
                  cursor: saving ? 'wait' : 'pointer',
                  opacity: saving ? 0.65 : 1,
                }}
              >
                {saving ? 'PLEASE WAIT…' : isSignup ? 'CREATE ACCOUNT' : 'SIGN IN'}
              </button>
            </form>
          </div>
        </section>
      </div>
    </main>
  )
}
