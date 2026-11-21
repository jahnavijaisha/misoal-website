import { useEffect, useState } from 'react'
import { updateMyProfile } from '../services/api'
import { useAuth } from '../context/AuthContext'

export default function EditProfilePage({ profile, onSaved, onPrivacySaved, onCancel }) {
  const { setUser } = useAuth()
  const [form, setForm] = useState({ name: '', bio: '', location: '', profile_picture: '' })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [privacySaving, setPrivacySaving] = useState(false)
  useEffect(() => { if (profile) setForm({ name: profile.name || '', bio: profile.bio || '', location: profile.location || '', profile_picture: profile.avatar || '' }) }, [profile])
  const change = (field) => (event) => setForm({ ...form, [field]: event.target.value })

  async function submit(event) {
    event.preventDefault(); setError(''); setSaving(true)
    try { const updated = await updateMyProfile(form); setUser((user) => ({ ...user, name: updated.name, bio: updated.bio, location: updated.location, profile_picture: updated.avatar })); onSaved(updated) } catch (err) { setError(err.message) } finally { setSaving(false) }
  }

  async function setVisibility(isPrivate) {
    if (privacySaving || profile?.is_private === isPrivate) return
    setError(''); setPrivacySaving(true)
    try {
      const updated = await updateMyProfile({ is_private: isPrivate })
      setUser((user) => ({ ...user, is_private: updated.is_private }))
      onPrivacySaved?.(updated)
    } catch (err) { setError(err.message) } finally { setPrivacySaving(false) }
  }

  return <main className="container auth-page"><form className="card auth-card vintage-zine-settings" onSubmit={submit}><p className="eyebrow vintage-zine-metadata">YOUR PROFILE</p><h1 className="vintage-zine-settings-title">Edit your profile</h1>{error && <p role="alert" className="form-error">{error}</p>}<label>Name<input value={form.name} onChange={change('name')} required /></label><label>Bio<textarea value={form.bio} onChange={change('bio')} maxLength="1000" /></label><label>Location<input value={form.location} onChange={change('location')} /></label><label>Avatar initials<input value={form.profile_picture} onChange={change('profile_picture')} maxLength="500" /></label><fieldset className="vintage-zine-visibility"><legend>ACCOUNT VISIBILITY</legend><div role="group" aria-label="Account visibility" className="vintage-zine-visibility-options"><button type="button" aria-pressed={!profile?.is_private} disabled={privacySaving} onClick={() => setVisibility(false)}>PUBLIC</button><button type="button" aria-pressed={profile?.is_private === true} disabled={privacySaving} onClick={() => setVisibility(true)}>PRIVATE</button></div><p className="vintage-zine-metadata">{privacySaving ? 'SAVING VISIBILITY…' : profile?.is_private ? 'PRIVATE ACCOUNTS ARE EXCLUDED FROM PUBLIC DISCOVERY.' : 'YOUR POSTS APPEAR IN PUBLIC DISCOVERY.'}</p></fieldset><div className="form-actions"><button type="button" className="secondary" onClick={onCancel}>Cancel</button><button className="primary" disabled={saving}>{saving ? 'Saving…' : 'Save profile'}</button></div></form></main>
}
