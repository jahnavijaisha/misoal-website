import { useEffect, useState } from 'react'
import { getExplore } from '../services/api'
import PostCard from '../components/PostCard'
import UserCard from '../components/UserCard'

export default function ExplorePage({ currentUser, onOpenProfile, onFollow, postActions, onError }) {
  const [data, setData] = useState({ posts: [], users: [] })
  const [loading, setLoading] = useState(true)
  useEffect(() => { setLoading(true); getExplore().then(setData).catch((error) => onError(error.message)).finally(() => setLoading(false)) }, [currentUser])
  async function follow(user) { const updated = await onFollow(user); setData((current) => ({ ...current, users: current.users.map((item) => item.id === updated.id ? updated : item) })) }
  async function like(post) { const updated = await postActions.onLike(post); setData((current) => ({ ...current, posts: current.posts.map((item) => item.id === updated.id ? updated : item) })) }
  function changeCommentCount(postId, delta) { postActions.onCommentCount(postId, delta); setData((current) => ({ ...current, posts: current.posts.map((item) => item.id === postId ? { ...item, comments: item.comments + delta } : item) })) }
  if (loading) return <main className="container status">Finding new things…</main>
  return <main className="container explore"><p className="eyebrow">DISCOVER</p><h1>Explore Misoal.</h1><div className="explore-grid"><section><h2>People to discover</h2>{data.users.map((user) => <UserCard key={user.id} user={user} currentUser={currentUser} onOpen={onOpenProfile} onFollow={follow} onError={onError} />)}</section><section className="feed"><h2>Recent posts</h2>{data.posts.map((post) => <PostCard post={post} key={post.id} authenticated={Boolean(currentUser)} {...postActions} onLike={like} onCommentCount={changeCommentCount} />)}</section></div></main>
}
