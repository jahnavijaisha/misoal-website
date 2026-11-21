import { useEffect, useState } from 'react'
import { getFollowers, getFollowing } from '../services/api'
import UserCard from '../components/UserCard'

const PAGE_SIZE = 20

export default function ConnectionsPage({ profile, kind, currentUser, onOpenProfile, onFollow, onError }) {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [offset, setOffset] = useState(0)
  const title = kind === 'followers' ? 'Followers' : 'Following'
  useEffect(() => {
    if (!profile) return
    setLoading(true)
    setUsers([]); setOffset(0); setHasMore(false); setLoading(true)
    const request = kind === 'followers' ? getFollowers(profile.id, PAGE_SIZE, 0) : getFollowing(profile.id, PAGE_SIZE, 0)
    request.then((page) => { setUsers(page); setOffset(page.length); setHasMore(page.length === PAGE_SIZE) }).catch((error) => onError(error.message)).finally(() => setLoading(false))
  }, [profile?.id, kind, currentUser])
  async function loadMore() {
    if (!profile || loadingMore) return
    setLoadingMore(true)
    try {
      const page = kind === 'followers' ? await getFollowers(profile.id, PAGE_SIZE, offset) : await getFollowing(profile.id, PAGE_SIZE, offset)
      setUsers((current) => [...current, ...page]); setOffset((current) => current + page.length); setHasMore(page.length === PAGE_SIZE)
    } catch (error) { onError(error.message) } finally { setLoadingMore(false) }
  }
  async function follow(user) { const updated = await onFollow(user); setUsers((current) => current.map((item) => item.id === updated.id ? updated : item)) }
  if (!profile || loading) return <main className="container status">Loading {title.toLowerCase()}…</main>
  return <main className="container explore"><p className="eyebrow">@{profile.username}</p><h1>{title}</h1>{users.length ? <section className="user-results">{users.map((user) => <UserCard key={user.id} user={user} currentUser={currentUser} onOpen={onOpenProfile} onFollow={follow} onError={onError} />)}</section> : <p className="status">No {title.toLowerCase()} yet.</p>}{hasMore && <button className="secondary load-more" disabled={loadingMore} onClick={loadMore}>{loadingMore ? 'Loading…' : `Load more ${title.toLowerCase()}`}</button>}</main>
}
