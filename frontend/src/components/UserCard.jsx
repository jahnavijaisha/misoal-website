import Avatar from './Avatar'

export default function UserCard({ user, currentUser, onOpen, onFollow, onError }) {
  const ownProfile = currentUser?.id === user.id
  async function follow() { try { await onFollow(user) } catch (error) { onError(error.message) } }
  return <article className="user-card card"><button className="user-card-main" onClick={() => onOpen(user.id)}><Avatar label={user.avatar} /><span><strong>{user.name}</strong><small>@{user.username}</small><small>{user.bio}</small></span></button><div className="user-card-footer"><span>{user.followers} followers</span>{currentUser && !ownProfile && <button className={user.is_following ? 'secondary' : 'primary'} onClick={follow}>{user.is_following ? 'Following' : 'Follow'}</button>}</div></article>
}
