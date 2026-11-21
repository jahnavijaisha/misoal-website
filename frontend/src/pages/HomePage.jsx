import CreatePost from '../components/CreatePost'
import PostCard from '../components/PostCard'

export default function HomePage({ posts, onCreate, loading, authenticated, onLogin, postActions, hasMore, loadingMore, onLoadMore }) {
  return <main className="container page-grid">
    <section className="feed"><div className="page-heading"><p className="eyebrow">YOUR SPACE</p><h1>Home feed</h1><p>Fresh thoughts from people you follow.</p></div>
      {authenticated ? <CreatePost onCreate={onCreate} /> : <section className="card sign-in-prompt"><p>Want to share a small moment?</p><button className="primary" onClick={onLogin}>Log in to post</button></section>}
      {loading ? <p className="status">Loading posts…</p> : posts.map((post) => <PostCard post={post} key={post.id} authenticated={authenticated} {...postActions} />)}
      {!loading && hasMore && <button className="secondary load-more" disabled={loadingMore} onClick={onLoadMore}>{loadingMore ? 'Loading…' : 'Load more posts'}</button>}
    </section>
    <aside className="side-note card"><p className="eyebrow">A QUIETER CORNER</p><h2>Make room for what matters.</h2><p>Misoal is a home for little discoveries, thoughts, and snapshots of your day.</p></aside>
  </main>
}
