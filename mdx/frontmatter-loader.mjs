import matter from 'gray-matter'

// The server imports just the header for the masthead and page metadata. A body edit
// produces identical loader output, so only the client article needs to refresh.
export default function frontmatterLoader(source) {
  const { data } = matter(source, {})

  if (typeof data.title !== 'string' || data.title === '') {
    throw new Error(`${this.resourcePath}: the frontmatter needs a title.`)
  }
  const dropCap = data.dropCap === true ? 'floral' : (data.dropCap ?? false)
  if (dropCap !== false && dropCap !== 'floral' && dropCap !== 'plain') {
    throw new Error(`${this.resourcePath}: dropCap must be true, false, "floral" or "plain".`)
  }

  const frontmatter = {
    title: data.title,
    dek: data.dek,
    author: data.author,
    // YAML reads a bare 2026-12-10 as a Date. Keep only the calendar day.
    date: data.date instanceof Date ? data.date.toISOString().slice(0, 10) : data.date,
    description: data.description,
    masthead: data.masthead !== false,
    dropCap,
  }
  return `export default ${JSON.stringify(frontmatter)}`
}
