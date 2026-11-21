import { useEffect, useState } from 'react'
import '../styles/vintage-zine.css'
import { ARCHIVE_POSTS, getPublicCollagePosts } from '../data/mockPublicArchive'
import { getPublicCollagePosts as fetchPublicCollagePosts } from '../services/api'

const fallbackPosts = getPublicCollagePosts(ARCHIVE_POSTS)

function imageFromContent(content = '') {
  const markdown = content.match(/^!\[(.*?)\]\((https?:\/\/[^\s)]+)\)$/i)
  if (markdown) return { caption: markdown[1], imageUrl: markdown[2] }
  const url = content.trim().match(/https?:\/\/[^\s)]+/i)?.[0]
  if (url && (/\.(?:png|jpe?g|gif|webp|avif)(?:\?|$)/i.test(url) || /images\.unsplash\.com/i.test(url))) {
    return { caption: '', imageUrl: url }
  }
  return { caption: content.trim(), imageUrl: '' }
}

function normalizeArchivePost(post) {
  if (post?.is_private === true || post?.accountPublic === false) return null
  const parsed = imageFromContent(post?.content)
  const imageUrl = post?.image_url || post?.imageUrl || parsed.imageUrl
  if (!imageUrl) return null
  const rawHandle = post?.handle || post?.username || post?.user?.username || 'archive'
  return {
    id: post.id ?? imageUrl,
    handle: rawHandle.startsWith('@') ? rawHandle : `@${rawHandle}`,
    issueTag: post.issueTag || post.issue_tag || 'PUBLIC ARCHIVE',
    caption: post.caption || parsed.caption || '',
    imageUrl,
  }
}

export default function PublicCollageGrid() {
  const [publicPosts, setPublicPosts] = useState(fallbackPosts)

  useEffect(() => {
    let active = true
    fetchPublicCollagePosts()
      .then((items) => {
        const normalized = Array.isArray(items) ? items.map(normalizeArchivePost).filter(Boolean) : []
        if (active && normalized.length) setPublicPosts(normalized)
      })
      .catch(() => {})
    return () => { active = false }
  }, [])

  return (
    <section className="vintage-zine-auth-box" aria-labelledby="public-archive-title">
      <header
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          marginBottom: '1.5rem',
        }}
      >
        <h2
          id="public-archive-title"
          style={{
            margin: 0,
            color: 'var(--ink-dark)',
            fontFamily: 'Oswald, Impact, sans-serif',
            fontSize: '1.1rem',
            fontWeight: 500,
            letterSpacing: '0.12em',
            textTransform: 'uppercase',
          }}
        >
          PUBLIC ARCHIVE WALL
        </h2>
        <span
          className="vintage-zine-metadata"
          style={{
            padding: '0.45rem 0.65rem',
            color: 'var(--sheet-white)',
            backgroundColor: 'var(--sage)',
          }}
        >
          PUBLIC ACCOUNTS ONLY
        </span>
      </header>

      <div className="vintage-zine-collage-grid">
        {publicPosts.map((post) => (
          <figure key={post.id} style={{ margin: 0 }}>
            <img src={post.imageUrl} alt={post.caption} loading="lazy" />
            <figcaption style={{ paddingTop: '0.75rem' }}>
              <div className="vintage-zine-metadata">
                {post.handle} · {post.issueTag}
              </div>
              <p
                style={{
                  margin: '0.45rem 0 0',
                  color: 'var(--ink-dark)',
                  fontFamily: '"Playfair Display", Georgia, serif',
                  fontSize: '1rem',
                  fontStyle: 'italic',
                  lineHeight: 1.4,
                }}
              >
                {post.caption}
              </p>
            </figcaption>
          </figure>
        ))}
      </div>
    </section>
  )
}
