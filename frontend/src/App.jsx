import './styles/vintage-zine.css'
import { useEffect, useState } from 'react'
import NavBar from './components/NavBar'
import { createPost, followUser, getMyProfile, getPosts, getProfile, likePost, unfollowUser, unlikePost } from './services/api'
import { useAuth } from './context/AuthContext'
import EditProfilePage from './pages/EditProfilePage'
import ConnectionsPage from './pages/ConnectionsPage'
import ExplorePage from './pages/ExplorePage'
import HomePage from './pages/HomePage'
import LoginPage from './pages/LoginPage'
import ProfilePage from './pages/ProfilePage'
import SearchPage from './pages/SearchPage'

const PAGE_SIZE = 20

export default function App() {
  const { user, loading: loadingAuth, authError, logout } = useAuth()
  const [page, setPage] = useState('home')
  const [posts, setPosts] = useState([])
  const [profile, setProfile] = useState(null)
  const [profileId, setProfileId] = useState(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [connectionKind, setConnectionKind] = useState('followers')
  const [loadingPosts, setLoadingPosts] = useState(true)
  const [loadingMorePosts, setLoadingMorePosts] = useState(false)
  const [hasMorePosts, setHasMorePosts] = useState(false)
  const [postsOffset, setPostsOffset] = useState(0)
  const [loadingProfile, setLoadingProfile] = useState(true)
  const [loadingMoreProfilePosts, setLoadingMoreProfilePosts] = useState(false)
  const [hasMoreProfilePosts, setHasMoreProfilePosts] = useState(false)
  const [profilePostsOffset, setProfilePostsOffset] = useState(0)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoadingPosts(true); setPosts([]); setPostsOffset(0)
    getPosts(PAGE_SIZE, 0).then((page) => {
      if (!active) return
      setPosts(page); setPostsOffset(page.length); setHasMorePosts(page.length === PAGE_SIZE)
    }).catch((e) => { if (active) setError(e.message) }).finally(() => { if (active) setLoadingPosts(false) })
    return () => { active = false }
  }, [user])
  useEffect(() => {
    const id = profileId || user?.id || 1
    let active = true
    setLoadingProfile(true)
    setProfile(null); setProfilePostsOffset(0)
    const request = user && id === user.id ? getMyProfile(PAGE_SIZE, 0) : getProfile(id, PAGE_SIZE, 0)
    request.then((result) => {
      if (!active) return
      setProfile(result); setProfilePostsOffset(result.posts.length); setHasMoreProfilePosts(result.posts.length < result.posts_count)
    }).catch((e) => { if (active) { setError(e.message); if (e.status === 401) setPage('login') } }).finally(() => { if (active) setLoadingProfile(false) })
    return () => { active = false }
  }, [user, profileId])

  async function loadMorePosts() {
    if (loadingMorePosts) return
    setLoadingMorePosts(true)
    try { const page = await getPosts(PAGE_SIZE, postsOffset); setPosts((current) => [...current, ...page]); setPostsOffset((current) => current + page.length); setHasMorePosts(page.length === PAGE_SIZE) }
    catch (e) { setError(e.message) } finally { setLoadingMorePosts(false) }
  }
  async function loadMoreProfilePosts() {
    if (!profile || loadingMoreProfilePosts) return
    setLoadingMoreProfilePosts(true)
    try {
      const page = user && profile.id === user.id
        ? await getMyProfile(PAGE_SIZE, profilePostsOffset)
        : await getProfile(profile.id, PAGE_SIZE, profilePostsOffset)
      setProfile((current) => ({ ...current, posts: [...current.posts, ...page.posts] }))
      setProfilePostsOffset((current) => current + page.posts.length)
      setHasMoreProfilePosts(profilePostsOffset + page.posts.length < page.posts_count)
    } catch (e) { setError(e.message) } finally { setLoadingMoreProfilePosts(false) }
  }

  function navigate(nextPage) {
    if (nextPage === 'profile' && user) setProfileId(null)
    setPage(nextPage)
  }
  function openProfile(id) { setProfileId(id); setPage('profile') }
  function updatePost(postId, updater) {
    setPosts((current) => current.map((post) => post.id === postId ? updater(post) : post))
    setProfile((current) => current ? { ...current, posts: current.posts.map((post) => post.id === postId ? updater(post) : post) } : current)
  }
  async function publish(text) {
    try { const post = await createPost(text); setPosts((current) => [post, ...current]); setPostsOffset((current) => current + 1); setProfile((current) => current && current.id === user.id ? { ...current, posts_count: current.posts_count + 1, posts: [post, ...current.posts] } : current); setProfilePostsOffset((current) => profile?.id === user.id ? current + 1 : current) } catch (e) { setError(e.message) }
  }
  async function toggleLike(post) {
    const updated = post.liked_by_me ? await unlikePost(post.id) : await likePost(post.id)
    updatePost(post.id, () => updated)
    return updated
  }
  function changeCommentCount(postId, delta) { updatePost(postId, (post) => ({ ...post, comments: post.comments + delta })) }
  async function toggleFollow(target) {
    if (!user) { setPage('login'); return }
    const updated = target.is_following ? await unfollowUser(target.id) : await followUser(target.id)
    if (profile?.id === target.id) setProfile((current) => ({ ...current, ...updated }))
    return updated
  }
  async function handleLogout() { try { await logout(); setProfileId(null); setPage('login'); setError('') } catch (e) { setError(`Could not sign out: ${e.message}`) } }
  function search(query) { setSearchQuery(query); setPage('search') }
  function openConnections(kind) { setConnectionKind(kind); setPage('connections') }
  const postActions = { onLike: toggleLike, onCommentCount: changeCommentCount, onOpenProfile: openProfile, onError: setError }

  if (loadingAuth) return <main className="container status">Restoring your session…</main>
  if (!user || page === 'login') return <LoginPage initialError={authError} onSuccess={() => { setProfileId(null); setPage('profile') }} />
  return (
    <>
      <NavBar page={page} onNavigate={navigate} user={user} onLogout={handleLogout} onSearch={search} />
      {error && <div className="alert container">{error}</div>}
      {page === 'home' && <HomePage posts={posts} onCreate={publish} loading={loadingPosts} authenticated={Boolean(user)} onLogin={() => setPage('login')} postActions={postActions} hasMore={hasMorePosts} loadingMore={loadingMorePosts} onLoadMore={loadMorePosts} />}
      {page === 'profile' && <ProfilePage profile={profile} loading={loadingProfile} isOwnProfile={Boolean(user && profile?.id === user.id)} onEdit={() => setPage('edit-profile')} currentUser={user} onFollow={toggleFollow} onConnections={openConnections} postActions={postActions} onError={setError} hasMorePosts={hasMoreProfilePosts} loadingMorePosts={loadingMoreProfilePosts} onLoadMorePosts={loadMoreProfilePosts} />}
      {page === 'connections' && <ConnectionsPage profile={profile} kind={connectionKind} currentUser={user} onOpenProfile={openProfile} onFollow={toggleFollow} onError={setError} />}
      {page === 'edit-profile' && <EditProfilePage profile={profile} onPrivacySaved={(updated) => { setProfile(updated); setProfilePostsOffset(updated.posts.length); setHasMoreProfilePosts(updated.posts.length < updated.posts_count) }} onSaved={(updated) => { setProfile(updated); setProfilePostsOffset(updated.posts.length); setHasMoreProfilePosts(updated.posts.length < updated.posts_count); setPage('profile') }} onCancel={() => setPage('profile')} />}
      {page === 'explore' && <ExplorePage currentUser={user} onOpenProfile={openProfile} onFollow={toggleFollow} postActions={postActions} onError={setError} />}
      {page === 'search' && <SearchPage query={searchQuery} currentUser={user} onOpenProfile={openProfile} onFollow={toggleFollow} onError={setError} />}
    </>
  )
}
