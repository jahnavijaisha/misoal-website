import Avatar from './Avatar'
import CommentSection from './CommentSection'

function timestamp(value) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

export default function PostCard({ post, authenticated, onLike, onCommentCount, onOpenProfile, onError }) {
  async function like() { try { await onLike(post) } catch (error) { onError(error.message) } }
  return <article className="post card">
    <Avatar label={post.avatar} />
    <div className="post-body">
      <header><button className="post-author" onClick={() => onOpenProfile(post.profile_id)}><strong>{post.name}</strong><span>@{post.username}</span></button><time dateTime={post.created_at}>{timestamp(post.created_at)}</time></header>
      <p>{post.text}</p>
      <footer><button className={post.liked_by_me ? 'action-button liked' : 'action-button'} onClick={like} disabled={!authenticated}>♡ {post.likes}</button><CommentSection post={post} authenticated={authenticated} onCountChange={onCommentCount} onError={onError} /></footer>
    </div>
  </article>
}
