import { useCallback, useEffect, useState } from 'react'
import { monitorApi } from './api.js'

const TOKEN_KEY = 'privacy-monitor-session-token'
const shortDate = (value) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : '—'

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || '')
  const [user, setUser] = useState(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [page, setPage] = useState('alerts')
  const [alerts, setAlerts] = useState([])
  const [connections, setConnections] = useState([])
  const [requests, setRequests] = useState([])
  const [includeIgnored, setIncludeIgnored] = useState(false)
  const [loading, setLoading] = useState({})
  const [errors, setErrors] = useState({})
  const [authError, setAuthError] = useState('')
  const [notice, setNotice] = useState('')
  const [registerMode, setRegisterMode] = useState(false)

  const setBusy = (key, value) => setLoading((current) => ({ ...current, [key]: value }))
  const setError = (key, value) => setErrors((current) => ({ ...current, [key]: value }))

  const clearSession = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY)
    setToken('')
    setUser(null)
    setAlerts([])
    setConnections([])
    setRequests([])
  }, [])

  useEffect(() => {
    if (!token) { setAuthLoading(false); return }
    let live = true
    monitorApi.me(token).then((currentUser) => { if (live) setUser(currentUser) }).catch(() => { if (live) clearSession() }).finally(() => { if (live) setAuthLoading(false) })
    return () => { live = false }
  }, [token, clearSession])

  const loadAlerts = useCallback(async () => {
    setBusy('alerts', true); setError('alerts', '')
    try { const result = await monitorApi.alerts(token, includeIgnored); setAlerts(result.items) }
    catch (error) { if (error.status === 401) clearSession(); setError('alerts', error.message) }
    finally { setBusy('alerts', false) }
  }, [token, includeIgnored, clearSession])
  const loadConnections = useCallback(async () => {
    setBusy('connections', true); setError('connections', '')
    try { setConnections(await monitorApi.connections(token)) }
    catch (error) { if (error.status === 401) clearSession(); setError('connections', error.message) }
    finally { setBusy('connections', false) }
  }, [token, clearSession])
  const loadRequests = useCallback(async () => {
    setBusy('requests', true); setError('requests', '')
    try { const result = await monitorApi.blockRequests(token); setRequests(result.items) }
    catch (error) { if (error.status === 401) clearSession(); setError('requests', error.message) }
    finally { setBusy('requests', false) }
  }, [token, clearSession])

  useEffect(() => { if (user) { loadAlerts(); loadConnections(); loadRequests() } }, [user, loadAlerts, loadConnections, loadRequests])

  async function authenticate(event) {
    event.preventDefault(); setAuthError(''); setBusy('auth', true)
    const data = new FormData(event.currentTarget)
    try {
      const result = registerMode
        ? await monitorApi.register(data.get('email'), data.get('password'))
        : await monitorApi.login(data.get('email'), data.get('password'))
      sessionStorage.setItem(TOKEN_KEY, result.access_token)
      setUser(result.user); setToken(result.access_token); setPage('alerts')
    } catch (error) { setAuthError(error.message) }
    finally { setBusy('auth', false) }
  }

  async function ignoreAlert(alert) {
    setError('alerts', ''); setNotice('')
    try { await monitorApi.ignoreAlert(token, alert.id); await loadAlerts(); setNotice('Alert ignored. You can find it by choosing “Include ignored”.') }
    catch (error) { setError('alerts', error.message) }
  }
  async function markRead(alert) {
    try { await monitorApi.readAlert(token, alert.id); setAlerts((items) => items.map((item) => item.id === alert.id ? { ...item, is_read: true } : item)) }
    catch (error) { setError('alerts', error.message) }
  }
  async function connectService(event) {
    event.preventDefault(); setError('connections', ''); setNotice(''); setBusy('connect', true)
    const form = event.currentTarget
    const data = new FormData(form)
    try { await monitorApi.connect(token, data.get('service_identifier')); form.reset(); await loadConnections(); setNotice('Service connected with your consent.') }
    catch (error) { setError('connections', error.message) }
    finally { setBusy('connect', false) }
  }
  async function disconnect(id) {
    setError('connections', '')
    try { await monitorApi.disconnect(token, id); await loadConnections() }
    catch (error) { setError('connections', error.message) }
  }
  async function submitReviewRequest(event, alert) {
    event.preventDefault(); setError('alerts', ''); setNotice('')
    const form = event.currentTarget
    const data = new FormData(form)
    try {
      const created = await monitorApi.createBlockRequest(token, alert.id, data.get('reason'))
      form.reset(); setNotice(`Review request recorded in Privacy Monitor. No website was notified. Current status: ${created.status.replaceAll('_', ' ').toLowerCase()}. This is not a block.`)
      await loadRequests()
    } catch (error) { setError('alerts', error.message) }
  }
  async function signOut() {
    try { await monitorApi.logout(token) }
    catch (error) {
      if (error.status !== 401) { setError('session', `Sign out failed: ${error.message}`); return }
    }
    clearSession(); setNotice(''); setErrors({})
  }

  if (authLoading) return <div className="screen-center"><div className="loading-orb" /><p>Restoring your session…</p></div>
  if (!user) return <main className="auth-screen">
    <section className="auth-card">
      <Brand />
      <p className="eyebrow">YOUR PRIVACY, IN VIEW</p>
      <h1>{registerMode ? 'Create your account' : 'Welcome back'}</h1>
      <p className="muted">Review security activity from services you choose to connect.</p>
      {authError && <div className="error-banner" role="alert">{authError}</div>}
      <form className="form-stack" onSubmit={authenticate}>
        <label>Email address<input name="email" type="email" autoComplete="email" required maxLength="254" /></label>
        <label>Password<input name="password" type="password" autoComplete={registerMode ? 'new-password' : 'current-password'} required minLength={registerMode ? 12 : 1} maxLength="128" /></label>
        {registerMode && <p className="field-hint">Use at least 12 characters. Your password is securely hashed by the server.</p>}
        <button className="button primary full" disabled={loading.auth}>{loading.auth ? 'Please wait…' : registerMode ? 'Create account' : 'Sign in'}</button>
      </form>
      <p className="switch-auth">{registerMode ? 'Already have an account?' : 'New to Privacy Monitor?'} <button className="link-button" onClick={() => { setRegisterMode(!registerMode); setAuthError('') }}>{registerMode ? 'Sign in' : 'Create an account'}</button></p>
      <p className="fine-print">You can record a request for a website developer; delivery is not connected yet. You cannot approve or perform blocks.</p>
    </section>
  </main>

  return <div className="app-shell">
    <aside className="sidebar">
      <Brand />
      <p className="nav-label">YOUR MONITOR</p>
      <nav aria-label="Main navigation">
        <button className={`nav-item ${page === 'alerts' ? 'selected' : ''}`} onClick={() => setPage('alerts')}><span className="nav-icon">◉</span> Security alerts <span className="nav-count">{alerts.filter((item) => !item.is_read && !item.is_ignored).length || ''}</span></button>
        <button className={`nav-item ${page === 'connections' ? 'selected' : ''}`} onClick={() => setPage('connections')}><span className="nav-icon">⌘</span> Connected services</button>
        <button className={`nav-item ${page === 'requests' ? 'selected' : ''}`} onClick={() => setPage('requests')}><span className="nav-icon">↗</span> Review requests</button>
      </nav>
      <div className="sidebar-bottom"><div className="account-chip"><span className="avatar">{user.email.slice(0, 1).toUpperCase()}</span><span className="account-email">{user.email}</span></div><button className="signout" onClick={signOut}>Sign out</button><p className="sidebar-note">Your connected services are always under your control.</p></div>
    </aside>

    <main className="main-area">
      <header className="topbar"><span className="secure-label"><span className="secure-dot" /> PRIVATE WORKSPACE</span><span className="topbar-date">{new Intl.DateTimeFormat(undefined, { dateStyle: 'full' }).format(new Date())}</span></header>
      <div className="content-wrap">
        {errors.session && <div className="error-banner" role="alert">{errors.session}<button className="text-action" onClick={signOut}>Retry sign out</button></div>}
        {notice && <div className="notice-banner" role="status">{notice}<button aria-label="Dismiss notice" onClick={() => setNotice('')}>×</button></div>}
        {page === 'alerts' && <>
          <div className="page-heading"><div><p className="eyebrow">STAY INFORMED</p><h1>Security alerts</h1><p className="muted">Understand noteworthy activity on services you’ve connected.</p></div><button className="button quiet" onClick={loadAlerts} disabled={loading.alerts}>↻ Refresh</button></div>
          <div className="summary-strip"><div><span className="summary-number">{alerts.length}</span><span className="summary-label">{includeIgnored ? 'alerts shown' : 'active alerts'}</span></div><span className="summary-separator"/><p>Each alert is a signal to review—not a decision or an action taken against anyone.</p><label className="toggle-label"><input type="checkbox" checked={includeIgnored} onChange={(event) => setIncludeIgnored(event.target.checked)} /> Include ignored</label></div>
          {errors.alerts && <ErrorPanel message={errors.alerts} onRetry={loadAlerts} />}
          {loading.alerts ? <LoadingState label="Loading alerts…" /> : alerts.length === 0 ? <EmptyState icon="✳" title={includeIgnored ? 'No alerts yet' : 'You’re all caught up'} body={includeIgnored ? 'Alerts from connected services will appear here when available.' : 'New alerts from your connected services will appear here.'} /> : <div className="alert-list">{alerts.map((alert) => <article className={`alert-card ${alert.is_read ? 'read' : ''}`} key={alert.id}>
            <div className={`risk-mark ${alert.risk_level.toLowerCase()}`}>{alert.risk_level === 'SUSPICIOUS' ? '!' : 'i'}</div>
            <div className="alert-body"><div className="alert-meta"><span className={`risk-badge ${alert.risk_level.toLowerCase()}`}>{alert.risk_level.toLowerCase()}</span><span>{alert.service_identifier}</span><span>·</span><time>{shortDate(alert.occurred_at)}</time>{alert.is_ignored && <span className="ignored-badge">Ignored</span>}</div><h2>{alert.explanation}</h2><p className="event-type">Activity pattern · {alert.event_type.replaceAll('_', ' ')}</p>
              {alert.enforcement_status && <p className="event-type" role="status">Protection integration reported {alert.enforcement_status.toLowerCase()}: {alert.enforcement_detail}</p>}
              <details className="request-details"><summary>Record a review request</summary><div className="review-note"><strong>This will not block anyone.</strong> Your request is saved in Privacy Monitor for the connected service’s authorized developer to review. No automatic notification is sent, and a review request itself does not block anyone.</div><form className="review-form" onSubmit={(event) => submitReviewRequest(event, alert)}><label className="sr-only" htmlFor={`reason-${alert.id}`}>Why should this activity be reviewed?</label><textarea id={`reason-${alert.id}`} name="reason" placeholder="Add context for your request…" minLength="3" maxLength="500" required rows="2" /><button className="button secondary" type="submit">Record review request</button></form></details>
              <div className="alert-actions">{!alert.is_read && <button className="text-action" onClick={() => markRead(alert)}>Mark as read</button>}{!alert.is_ignored && <button className="text-action" onClick={() => ignoreAlert(alert)}>Ignore alert</button>}</div>
            </div><div className="unread-dot" aria-label={alert.is_read ? 'Read' : 'Unread'} />
          </article>)}</div>}
        </>}
        {page === 'connections' && <>
          <div className="page-heading"><div><p className="eyebrow">YOU’RE IN CONTROL</p><h1>Connected services</h1><p className="muted">Choose which registered services may send you security alerts.</p></div><button className="button quiet" onClick={loadConnections} disabled={loading.connections}>↻ Refresh</button></div>
          {errors.connections && <ErrorPanel message={errors.connections} onRetry={loadConnections} />}
          <section className="connect-panel"><div className="panel-icon">＋</div><div className="connect-copy"><h2>Connect a service</h2><p>Enter its service identifier. We’ll verify it with Privacy Shield before recording your consent.</p></div><form className="connect-form" onSubmit={connectService}><label className="sr-only" htmlFor="service-id">Service identifier</label><input id="service-id" name="service_identifier" placeholder="e.g. example-site" minLength="3" maxLength="120" pattern="[A-Za-z0-9][A-Za-z0-9._-]*" required /><button className="button primary" disabled={loading.connect}>{loading.connect ? 'Verifying…' : 'Connect'}</button></form><p className="consent-copy">By connecting, you consent to receive security alerts from this service. You can disconnect at any time.</p></section>
          <div className="section-title"><h2>Your services</h2><span>{connections.length} connected</span></div>
          {loading.connections ? <LoadingState label="Loading connected services…" /> : connections.length === 0 ? <EmptyState icon="⌘" title="No connected services" body="Connect a registered service above to receive its security alerts here." /> : <div className="service-list">{connections.map((connection) => <article className="service-card" key={connection.id}><div className="service-avatar">{connection.service_name.slice(0, 1).toUpperCase()}</div><div className="service-info"><h3>{connection.service_name}</h3><p>{connection.service_identifier}</p><span>Connected {shortDate(connection.consented_at)}</span></div><span className="status-pill active">{connection.status.toLowerCase()}</span><button className="button outline-danger" onClick={() => disconnect(connection.id)}>Disconnect</button></article>)}</div>}
        </>}
        {page === 'requests' && <>
          <div className="page-heading"><div><p className="eyebrow">YOUR REQUESTS</p><h1>Review requests</h1><p className="muted">Track requests you’ve recorded for your connected services.</p></div><button className="button quiet" onClick={loadRequests} disabled={loading.requests}>↻ Refresh</button></div>
          <div className="request-explainer"><span>↗</span><p><strong>A request is not a block.</strong> Requests are stored in Privacy Monitor only; website notification and developer-review controls are not connected yet. Users cannot approve, reject, or enforce requests. A completed status requires verified enforcement by a future website integration.</p></div>
          {errors.requests && <ErrorPanel message={errors.requests} onRetry={loadRequests} />}
          {loading.requests ? <LoadingState label="Loading requests…" /> : requests.length === 0 ? <EmptyState icon="↗" title="No review requests" body="If an alert needs a website developer’s attention, you can request a review from its alert card." /> : <div className="request-list">{requests.map((request) => <article className="request-card" key={request.id}><div className="request-card-top"><span className="request-service">{request.service_name} <span>· {request.service_identifier}</span></span><StatusBadge status={request.status} /></div><p className="request-reason">“{request.reason}”</p><div className="request-footer"><span>Submitted {shortDate(request.created_at)}</span><span>Updated {shortDate(request.updated_at)}</span></div><p className="status-help">{statusExplanation(request.status)}</p><p className="status-help">Integration: <StatusBadge status={request.integration_status} /> {integrationStatusExplanation(request.integration_status)}</p></article>)}</div>}
        </>}
        <footer className="footer-note">Privacy Monitor is independent from the services you connect. <span>Alerts are informational; block decisions belong to each service’s authorized developer.</span></footer>
      </div>
    </main>
  </div>
}

function Brand() { return <div className="brand"><span className="brand-mark">p</span><span>privacy<span className="brand-light">monitor</span></span></div> }
function LoadingState({ label }) { return <div className="loading-state"><div className="loading-orb"/><span>{label}</span></div> }
function EmptyState({ icon, title, body }) { return <div className="empty-state"><div className="empty-icon">{icon}</div><h2>{title}</h2><p>{body}</p></div> }
function ErrorPanel({ message, onRetry }) { return <div className="error-panel" role="alert"><span>{message}</span><button className="text-action" onClick={onRetry}>Try again</button></div> }
function StatusBadge({ status }) { return <span className={`status-pill status-${status.toLowerCase()}`}>{status.replaceAll('_', ' ').toLowerCase()}</span> }
function statusExplanation(status) {
  if (status === 'PENDING_REVIEW') return 'Recorded in Privacy Monitor and available for the service developer to review. No automatic notification is sent.'
  if (status === 'APPROVED') return 'The website approved the request. This does not confirm that blocking was completed.'
  if (status === 'REJECTED') return 'The website did not approve this request.'
  return 'The request status will appear here when it changes.'
}
function integrationStatusExplanation(status) {
  if (status === 'NOT_INTEGRATED') return 'No protection component is connected.'
  if (status === 'UNAVAILABLE') return 'The last connected component is unavailable.'
  if (status === 'PENDING') return 'An approved instruction is awaiting a verified result.'
  if (status === 'APPROVED') return 'The developer approved the instruction; no enforcement result is recorded.'
  if (status === 'COMPLETED') return 'The connected component reported a verified outcome.'
  if (status === 'FAILED') return 'The connected component reported a failed outcome.'
  return 'No integration result is recorded.'
}
