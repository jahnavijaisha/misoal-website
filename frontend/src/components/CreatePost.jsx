import { useState } from 'react'

export default function CreatePost({ onCreate }) {
  const [text, setText] = useState('')
  const [saving, setSaving] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (!text.trim()) return
    setSaving(true)
    try { await onCreate(text.trim()); setText('') } finally { setSaving(false) }
  }

  return <form className="create-post card" onSubmit={submit}>
    <textarea value={text} onChange={(event) => setText(event.target.value)} placeholder="Share a small moment..." maxLength="1000" />
    <div className="create-actions"><span>{text.length}/1000</span><button className="primary" disabled={!text.trim() || saving}>{saving ? 'Posting…' : 'Post'}</button></div>
  </form>
}
