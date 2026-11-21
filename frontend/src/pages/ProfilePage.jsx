import Avatar from '../components/Avatar'
import PostCard from '../components/PostCard'

export default function ProfilePage({ profile, loading, isOwnProfile, onEdit, currentUser, onFollow, onConnections, postActions, onError, hasMorePosts, loadingMorePosts, onLoadMorePosts }) {
  if (loading) return <main className="container status">Loading profile…</main>
  if (!profile) return <main className="container status">We couldn’t load this profile.</main>
  async function follow() { try { await onFollow(profile) } catch (error) { onError(error.message) } }
  return <main className="container profile-page">
    <section className="profile-hero card"><Avatar label={profile.avatar} large /><div><p className="eyebrow">@{profile.username}</p><h1>{profile.name}</h1><p>{profile.bio}</p><p className="location">⌖ {profile.location}</p>{isOwnProfile && <button className="secondary" onClick={onEdit}>Edit profile</button>}{currentUser && !isOwnProfile && <button className={profile.is_following ? 'secondary' : 'primary'} onClick={follow}>{profile.is_following ? 'Following' : 'Follow'}</button>}</div></section>
    <section className="stats card"><div><strong>{profile.posts_count}</strong><span>Posts</span></div><button onClick={() => onConnections('followers')}><strong>{profile.followers}</strong><span>Followers</span></button><button onClick={() => onConnections('following')}><strong>{profile.following}</strong><span>Following</span></button></section>
    <section className="feed"><div className="section-title"><h2>Posts by {profile.name.split(' ')[0]}</h2></div>{profile.posts.map((post) => <PostCard post={post} key={post.id} authenticated={Boolean(currentUser)} {...postActions} onError={onError} />)}{hasMorePosts && <button className="secondary load-more" disabled={loadingMorePosts} onClick={onLoadMorePosts}>{loadingMorePosts ? 'Loading…' : 'Load more posts'}</button>}</section>
  </main>
}
