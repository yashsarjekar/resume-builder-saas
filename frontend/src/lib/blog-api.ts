/**
 * Blog API client — server-side only (Next.js Server Components + ISR).
 *
 * All functions use native fetch() with Next.js ISR cache tags so that
 * Railway revalidates stale pages automatically every hour. No axios,
 * no localStorage — these run on the server.
 *
 * API base: NEXT_PUBLIC_API_URL (e.g. https://…railway.app)
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

// ── Shared fetch helper ────────────────────────────────────────────────────

/**
 * Thrown when the API could not be reached / returned an error (not a 404).
 * Pages let it propagate so Next.js keeps serving the last good ISR copy
 * instead of rendering and CACHING a 404 — which is what de-indexed most
 * blog posts when the backend rate-limited the frontend's server fetches.
 */
export class BlogApiError extends Error {}

async function fetchOnce(path: string, revalidate: number, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(`${API_URL}${path}`, {
      next: { revalidate },
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Fetch JSON from the blog API with retries.
 * Returns null only for a genuine 404. Any other failure returns null when
 * `strict` is false, or throws BlogApiError when `strict` is true.
 */
async function apiFetch<T>(
  path: string,
  revalidate = 3600,
  timeoutMs = 10000,
  strict = false,
): Promise<T | null> {
  let lastError = 'unknown error';
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const res = await fetchOnce(path, revalidate, timeoutMs);
      if (res.status === 404) return null;
      if (res.ok) return (await res.json()) as T;
      lastError = `HTTP ${res.status}`;
      if (res.status !== 429 && res.status < 500) break; // other 4xx: don't retry
    } catch (err) {
      lastError = err instanceof Error ? err.message : String(err);
    }
    await new Promise((r) => setTimeout(r, 500 * 2 ** attempt));
  }
  if (strict) throw new BlogApiError(`Blog API ${path} failed: ${lastError}`);
  return null;
}

// ── Types (matches existing BlogPost interface in blog.ts) ─────────────────

export interface BlogPost {
  slug:        string;
  title:       string;
  excerpt:     string;
  content:     string;
  category:    'resume-tips' | 'interview-prep' | 'career-advice';
  tags:        string[];
  author:      string;
  publishedAt: string;   // ISO date string
  readTime:    number;
  featured?:   boolean;
  metaDescription?: string;
  primaryKeyword?:  string;
  /** true when status === 'unlisted': still readable, but noindex */
  unlisted?:        boolean;
}

// ── Raw API response shapes ────────────────────────────────────────────────

interface ApiPost {
  id:               number;
  slug:             string;
  title:            string;
  excerpt:          string | null;
  content?:         string | null;
  category:         string;
  tags:             string[];
  author:           string;
  read_time:        number;
  featured:         boolean;
  status:           string;
  meta_description: string | null;
  primary_keyword:  string | null;
  published_at:     string | null;
}

interface ApiListResponse {
  posts:       ApiPost[];
  total:       number;
  page:        number;
  per_page:    number;
  total_pages: number;
}

// ── Transform snake_case API → camelCase BlogPost ──────────────────────────

function toPost(raw: ApiPost): BlogPost {
  return {
    slug:             raw.slug,
    title:            raw.title,
    excerpt:          raw.excerpt ?? '',
    content:          raw.content ?? '',
    category:         raw.category as BlogPost['category'],
    tags:             raw.tags ?? [],
    author:           raw.author,
    publishedAt:      raw.published_at ?? new Date().toISOString(),
    readTime:         raw.read_time,
    featured:         raw.featured,
    metaDescription:  raw.meta_description ?? undefined,
    primaryKeyword:   raw.primary_keyword ?? undefined,
    unlisted:         raw.status === 'unlisted',
  };
}

// ── Public API functions ───────────────────────────────────────────────────

/**
 * Fetch the latest published posts (API caps per_page at 50).
 * Used for JSON-LD schema on the blog index page.
 */
export async function fetchAllPosts(): Promise<BlogPost[]> {
  const data = await apiFetch<ApiListResponse>('/api/blog?per_page=50', 3600, 10000, true);
  return data?.posts.map(toPost) ?? [];
}

/**
 * Fetch featured posts only.
 */
export async function fetchFeaturedPosts(): Promise<BlogPost[]> {
  const data = await apiFetch<ApiListResponse>('/api/blog?featured=true&per_page=10');
  return data?.posts.map(toPost) ?? [];
}

/**
 * Fetch posts by category (up to 50).
 */
export async function fetchPostsByCategory(category: string): Promise<BlogPost[]> {
  const data = await apiFetch<ApiListResponse>(
    `/api/blog?category=${encodeURIComponent(category)}&per_page=50`,
    3600,
    10000,
    true,
  );
  return data?.posts.map(toPost) ?? [];
}

/**
 * Fetch a single post by slug including full HTML content.
 * Returns null if not found (triggers Next.js notFound()).
 */
export async function fetchBlogPost(slug: string): Promise<BlogPost | null> {
  // strict: a network/429/5xx error throws (keeps the cached page) instead
  // of returning null, which the page would turn into a cached 404
  const raw = await apiFetch<ApiPost>(`/api/blog/${encodeURIComponent(slug)}`, 3600, 10000, true);
  return raw ? toPost(raw) : null;
}

/**
 * Fetch all published slugs for generateStaticParams().
 */
export async function fetchAllSlugs(): Promise<string[]> {
  const data = await apiFetch<{ slug: string }[]>('/api/blog/slugs');
  return data?.map((e) => e.slug) ?? [];
}

// ── Sitemap entry ──────────────────────────────────────────────────────────

export interface BlogSitemapEntry {
  slug:         string;
  published_at: string | null;
  updated_at:   string | null;
}

/**
 * Fetch slug + dates for all published posts (used by sitemap.ts).
 */
export async function fetchSitemapData(): Promise<BlogSitemapEntry[]> {
  const data = await apiFetch<BlogSitemapEntry[]>('/api/blog/sitemap-data', 0);
  return data ?? [];
}

/**
 * Fetch one page of published posts (newest first) for the /blog/page/[n] archive.
 * The archive guarantees every post has at least one crawlable internal link.
 */
export const ARCHIVE_PAGE_SIZE = 24;

export async function fetchPostsPage(
  page: number,
): Promise<{ posts: BlogPost[]; total: number; totalPages: number }> {
  const data = await apiFetch<ApiListResponse>(
    `/api/blog?page=${page}&per_page=${ARCHIVE_PAGE_SIZE}`,
    3600,
    10000,
    true,
  );
  return {
    posts: data?.posts.map(toPost) ?? [],
    total: data?.total ?? 0,
    totalPages: data?.total_pages ?? 0,
  };
}

// Small stable hash so each post links to a different slice of its category
function slugHash(slug: string): number {
  let h = 0;
  for (let i = 0; i < slug.length; i++) h = (h * 31 + slug.charCodeAt(i)) >>> 0;
  return h;
}

/**
 * Fetch related posts: same category, excluding the given slug (up to `limit`).
 *
 * Instead of always returning the newest posts (which left older posts with
 * zero internal links), pick a page of the category deterministically from
 * the slug hash so internal links are spread across the whole archive.
 */
export async function fetchRelatedPosts(slug: string, category: string, limit = 3): Promise<BlogPost[]> {
  const perPage = limit + 1;
  const cat = encodeURIComponent(category);
  const first = await apiFetch<ApiListResponse>(`/api/blog?category=${cat}&per_page=${perPage}`);
  if (!first) return [];
  let posts = first.posts;
  if (first.total_pages > 1) {
    const page = (slugHash(slug) % first.total_pages) + 1;
    if (page !== 1) {
      const picked = await apiFetch<ApiListResponse>(
        `/api/blog?category=${cat}&per_page=${perPage}&page=${page}`,
      );
      if (picked && picked.posts.length >= 2) posts = picked.posts;
    }
  }
  return posts.map(toPost).filter((p) => p.slug !== slug).slice(0, limit);
}
