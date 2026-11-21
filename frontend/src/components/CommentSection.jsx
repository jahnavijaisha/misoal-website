import { useRef, useState } from 'react'
import { addComment, deleteComment, getComments } from '../services/api'

const PAGE_SIZE = 20

export default function CommentSection({ post, authenticated, onCountChange, onError }) {
  const [open, setOpen] = useState(false)
  const [comments, setComments] = useState([])
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [text, setText] = useState('')
  const [offset, setOffset] = useState(0)
  const localCreatedIds = useRef(new Set())

  async function toggle() {
    if (!open && !loaded) { setLoading(true); try { const page = await getComments(post.id, PAGE_SIZE, 0); setComments(page); setOffset(page.length); setHasMore(page.length === PAGE_SIZE); setLoaded(true) } catch (e) { onError(e.message) } finally { setLoading(false) } }
    setOpen(!open)
  }
  async function loadMore() {
    setLoadingMore(true)
    try {
      const page = await getComments(post.id, PAGE_SIZE, offset)
      setComments((current) => [...new Map([...current, ...page].map((comment) => [comment.id, comment])).values()].sort((a, b) => new Date(a.created_at) - new Date(b.created_at) || a.id - b.id))
      setOffset((current) => current + page.length); setHasMore(page.length === PAGE_SIZE)
    }
    catch (e) { onError(e.message) } finally { setLoadingMore(false) }
  }
  async function submit(event) {
    event.preventDefault(); if (!text.trim()) return
    try { const comment = await addComment(post.id, text.trim()); localCreatedIds.current.add(comment.id); setComments((current) => [...current, comment].sort((a, b) => new Date(a.created_at) - new Date(b.created_at) || a.id - b.id)); setText(''); onCountChange(post.id, 1) } catch (e) { onError(e.message) }
  }
  async function remove(id) {
    try {
      await deleteComment(id)
      const wasFetched = !localCreatedIds.current.delete(id)
      setComments((current) => current.filter((comment) => comment.id !== id))
      if (wasFetched) setOffset((current) => Math.max(0, current - 1))
      onCountChange(post.id, -1)
    } catch (e) { onError(e.message) }
  }
  return (
    <section className="comments">
      <button className="action-button" onClick={toggle}>◌ {post.comments} comments</button>
      {open && <div className="comment-panel">
        {loading ? <p>Loading comments…</p> : comments.map((comment) => (
          <div className="comment" key={comment.id}>
            <span><strong>{comment.name}</strong> @{comment.username}</span>
            <p>{comment.content}</p>
            {comment.can_delete && <button className="link-button" onClick={() => remove(comment.id)}>Delete</button>}
          </div>
        ))}
        {hasMore && <button className="secondary load-more" disabled={loadingMore} onClick={loadMore}>{loadingMore ? 'Loading…' : 'Load more comments'}</button>}
        {authenticated ? <form onSubmit={submit} className="comment-form">
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Add a comment" maxLength="1000" />
          <button className="primary">Reply</button>
        </form> : <p className="muted">Log in to join the conversation.</p>}
      </div>}
    </section>
  )
}
