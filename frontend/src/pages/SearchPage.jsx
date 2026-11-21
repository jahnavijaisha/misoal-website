import { useEffect, useState } from 'react'
import { searchUsers } from '../services/api'
import UserCard from '../components/UserCard'

export default function SearchPage({ query, currentUser, onOpenProfile, onFollow, onError }) {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  useEffect(() => { setLoading(true); searchUsers(query).then(setUsers).catch((error) => onError(error.message)).finally(() => setLoading(false)) }, [query, currentUser])
  async function follow(user) { const updated = await onFollow(user); setUsers((current) => current.map((item) => item.id === updated.id ? updated : item)) }
  return <main className="container explore"><p className="eyebrow">SEARCH</p><h1>People matching “{query}”</h1>{loading ? <p className="status">Searching…</p> : users.length ? <section className="user-results">{users.map((user) => <UserCard key={user.id} user={user} currentUser={currentUser} onOpen={onOpenProfile} onFollow={follow} onError={onError} />)}</section> : <p className="status">No people found. Try a name or username.</p>}</main>
}
