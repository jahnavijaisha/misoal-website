export const ARCHIVE_POSTS = [
  {
    id: 'archive-001',
    handle: '@studio.margot',
    accountPublic: true,
    issueTag: 'ISSUE 01 · SPRING 2013',
    caption: 'Soft light, sharp tailoring, and nowhere to be.',
    imageUrl: 'https://images.unsplash.com/photo-1539109136881-3be0616acf4b?auto=format&fit=crop&w=1200&q=85',
  },
  {
    id: 'archive-002',
    handle: '@afterhours.archive',
    accountPublic: true,
    issueTag: 'ISSUE 02 · CITY NOTES',
    caption: 'A little undone, exactly as intended.',
    imageUrl: 'https://images.unsplash.com/photo-1529139574466-a303027c1d8b?auto=format&fit=crop&w=1200&q=85',
  },
  {
    id: 'archive-003',
    handle: '@the.grey.room',
    accountPublic: true,
    issueTag: 'ISSUE 03 · IN BETWEEN',
    caption: 'Found textures from a slow afternoon.',
    imageUrl: 'https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=1200&q=85',
  },
  {
    id: 'archive-004',
    handle: '@velvetweekday',
    accountPublic: true,
    issueTag: 'ISSUE 04 · NO. 04',
    caption: 'The pieces we reach for without thinking.',
    imageUrl: 'https://images.unsplash.com/photo-1485230895905-ec40ba36b9bc?auto=format&fit=crop&w=1200&q=85',
  },
  {
    id: 'archive-005',
    handle: '@smallhours.jpg',
    accountPublic: true,
    issueTag: 'ISSUE 05 · NIGHT STUDY',
    caption: 'Last train, borrowed coat, favorite song.',
    imageUrl: 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=1200&q=85',
  },
  {
    id: 'archive-006',
    handle: '@private.lookbook',
    accountPublic: false,
    issueTag: 'ISSUE 06 · PERSONAL FILE',
    caption: 'A private page from the winter notebook.',
    imageUrl: 'https://images.unsplash.com/photo-1539008835657-9e8e9680c956?auto=format&fit=crop&w=1200&q=85',
  },
  {
    id: 'archive-007',
    handle: '@paper.moodboard',
    accountPublic: true,
    issueTag: 'ISSUE 07 · AFTER IMAGE',
    caption: 'An old favorite, seen in a different light.',
    imageUrl: 'https://images.unsplash.com/photo-1524504388940-b1c1722653e1?auto=format&fit=crop&w=1200&q=85',
  },
]

export function getPublicCollagePosts(posts) {
  return posts.filter((post) => post.accountPublic === true && post.is_private !== true)
}
