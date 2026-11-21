import { useState } from 'react'
import { useAuth } from '../context/AuthContext'

export default function RegisterPage({ onSuccess, onLogin }) {
  const { register } = useAuth()
  const [form, setForm] = useState({ name: '', username: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const change = (field) => (event) => setForm({ ...form, [field]: event.target.value })

  async function submit(event) {
    event.preventDefault(); setError(''); setSaving(true)
    try { await register(form); onSuccess() } catch (err) { setError(err.message) } finally { setSaving(false) }
  }

  return <main className="container auth-page"><form className="card auth-card" onSubmit={submit}><p className="eyebrow">MAKE A HOME HERE</p><h1>Create your account</h1>{error && <p className="form-error">{error}</p>}<label>Name<input value={form.name} onChange={change('name')} autoComplete="name" required /></label><label>Username<input value={form.username} onChange={change('username')} autoComplete="username" minLength="3" required /></label><label>Email<input type="email" value={form.email} onChange={change('email')} autoComplete="email" required /></label><label>Password <small>12+ characters</small><input type="password" value={form.password} onChange={change('password')} autoComplete="new-password" minLength="12" required /></label><button className="primary" disabled={saving}>{saving ? 'Creating account…' : 'Create account'}</button><p>Already have an account? <button type="button" className="link-button" onClick={onLogin}>Log in</button></p></form></main>
}
