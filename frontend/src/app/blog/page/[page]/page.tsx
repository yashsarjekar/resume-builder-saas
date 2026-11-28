import { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { fetchPostsPage } from '@/lib/blog-api';

// Paginated archive of ALL blog posts. The /blog index only shows the latest
// posts per category, so without this page older posts had no internal links
// and Google left them as "Discovered – currently not indexed".
export const revalidate = 3600;

interface PageProps {
  params: Promise<{ page: string }>;
}

const BASE = 'https://resumebuilder.pulsestack.in';

const categoryLabels: Record<string, string> = {
  'resume-tips': 'Resume Tips',
  'interview-prep': 'Interview Prep',
  'career-advice': 'Career Advice',
};

function parsePage(raw: string): number | null {
  if (!/^\d+$/.test(raw)) return null;
  const n = parseInt(raw, 10);
  return n >= 1 ? n : null;
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { page } = await params;
  const n = parsePage(page);
  if (!n) return {};
  return {
    title: `All Career Articles – Page ${n} | Resume Builder AI Blog`,
    description: `Browse every resume, interview and career guide on the Resume Builder AI blog (page ${n}).`,
    alternates: { canonical: `${BASE}/blog/page/${n}` },
    robots: { index: true, follow: true },
  };
}

export default async function BlogArchivePage({ params }: PageProps) {
  const { page } = await params;
  const n = parsePage(page);
  if (!n) notFound();

  const { posts, total, totalPages } = await fetchPostsPage(n);
  if (posts.length === 0) notFound();

  return (
    <div className="min-h-screen bg-[#050816] text-white">
      <section className="pt-16 pb-10">
        <div className="container mx-auto px-4 max-w-5xl">
          <nav className="text-sm text-gray-500 mb-4">
            <Link href="/" className="hover:text-white">Home</Link>
            {' / '}
            <Link href="/blog" className="hover:text-white">Blog</Link>
            {' / '}
            <span className="text-gray-300">All articles</span>
          </nav>
          <h1 className="text-3xl md:text-4xl font-black tracking-tight mb-2">
            All Articles{n > 1 ? ` – Page ${n}` : ''}
          </h1>
          <p className="text-gray-400">
            {total} guides on resumes, interviews and careers · page {n} of {totalPages}
          </p>
        </div>
      </section>

      <section className="pb-12">
        <div className="container mx-auto px-4 max-w-5xl">
          <ul className="divide-y divide-white/10 border-y border-white/10">
            {posts.map((post) => (
              <li key={post.slug} className="py-5">
                <Link href={`/blog/${post.slug}`} className="group block">
                  <span className="text-xs uppercase tracking-wide text-indigo-300">
                    {categoryLabels[post.category] ?? post.category}
                  </span>
                  <h2 className="text-lg font-semibold text-white group-hover:text-indigo-300 transition-colors mt-1">
                    {post.title}
                  </h2>
                  {post.excerpt && (
                    <p className="text-sm text-gray-400 mt-1 line-clamp-2">{post.excerpt}</p>
                  )}
                  <span className="text-xs text-gray-600 mt-1 block">
                    {new Date(post.publishedAt).toLocaleDateString('en-US', {
                      year: 'numeric', month: 'short', day: 'numeric',
                    })}
                    {' · '}
                    {post.readTime} min read
                  </span>
                </Link>
              </li>
            ))}
          </ul>

          <nav className="flex items-center justify-between mt-8 text-sm" aria-label="Pagination">
            {n > 1 ? (
              <Link href={`/blog/page/${n - 1}`} rel="prev" className="text-indigo-300 hover:text-white">
                ← Newer articles
              </Link>
            ) : <span />}
            <div className="flex flex-wrap gap-2 justify-center">
              {Array.from({ length: totalPages }, (_, i) => i + 1).map((p) => (
                <Link
                  key={p}
                  href={`/blog/page/${p}`}
                  aria-current={p === n ? 'page' : undefined}
                  className={`px-3 py-1 rounded ${p === n ? 'bg-indigo-600 text-white' : 'text-gray-400 hover:text-white'}`}
                >
                  {p}
                </Link>
              ))}
            </div>
            {n < totalPages ? (
              <Link href={`/blog/page/${n + 1}`} rel="next" className="text-indigo-300 hover:text-white">
                Older articles →
              </Link>
            ) : <span />}
          </nav>
        </div>
      </section>
    </div>
  );
}
