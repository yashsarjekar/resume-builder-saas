import { Metadata } from 'next';
import Link from 'next/link';

const BASE = 'https://resumebuilder.pulsestack.in';

export const metadata: Metadata = {
  title: 'About Resume Builder AI | Who Builds It and How It Works',
  description:
    'Resume Builder AI is an independent product made in India by Yash. Learn how the ATS check works, how our guides are written, and how to contact us.',
  alternates: { canonical: `${BASE}/about` },
  robots: { index: true, follow: true },
};

// AboutPage + founder Person schema: tells Google there is a real, accountable
// person and organisation behind the site and its content.
const jsonLd = {
  '@context': 'https://schema.org',
  '@type': 'AboutPage',
  url: `${BASE}/about`,
  name: 'About Resume Builder AI',
  mainEntity: {
    '@type': 'Organization',
    name: 'Resume Builder AI',
    url: BASE,
    email: 'resumebuilder.pulsestack@gmail.com',
    foundingLocation: { '@type': 'Place', name: 'India' },
    founder: { '@type': 'Person', name: 'Yash', jobTitle: 'Founder' },
    sameAs: [
      'https://www.youtube.com/@resumebuilder.pulsestack',
      'https://www.instagram.com/resumebuilder.pulsestack.in/',
    ],
  },
};

export default function AboutPage() {
  return (
    <div className="min-h-screen bg-[#050816] text-white">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <div className="container mx-auto px-4 max-w-3xl py-16">
        <p className="text-indigo-400 text-sm font-semibold uppercase tracking-widest mb-3">About</p>
        <h1 className="text-4xl font-black tracking-tight mb-6">A small, independent resume tool made in India</h1>

        <div className="space-y-6 text-gray-300 leading-relaxed">
          <p>
            Resume Builder AI is built and run by <strong className="text-white">Yash</strong>, an independent
            founder in India. It started from a simple frustration: job seekers send the same resume to dozens of
            jobs without knowing whether the software that screens applications can even read it, or which skills
            from the job post are missing.
          </p>

          <h2 className="text-2xl font-bold text-white pt-4">What the product does</h2>
          <ul className="list-disc pl-6 space-y-2">
            <li>Checks your resume against a specific job description and shows a match score.</li>
            <li>Lists the skills and keywords from the job that your resume doesn&apos;t mention.</li>
            <li>Helps you rewrite your resume, cover letter and LinkedIn profile for a specific role.</li>
          </ul>
          <p>
            The score is a guide, not a promise: no tool can guarantee an interview. We only suggest adding skills
            you genuinely have.
          </p>

          <h2 className="text-2xl font-bold text-white pt-4">How our guides are written</h2>
          <p>
            Articles on our <Link href="/blog" className="text-indigo-300 underline">blog</Link> are drafted with
            the help of AI and published under the Resume Builder Team name. We focus on practical, specific advice
            and remove or consolidate articles that duplicate each other or fall short. If you spot something wrong
            or outdated, email us and we&apos;ll fix it.
          </p>

          <h2 className="text-2xl font-bold text-white pt-4">Pricing</h2>
          <p>
            The ATS check is free to start. Paid plans are one-time passes with no auto-renewal — see{' '}
            <Link href="/pricing" className="text-indigo-300 underline">pricing</Link>.
          </p>

          <h2 className="text-2xl font-bold text-white pt-4">Contact</h2>
          <p>
            Questions, feedback or corrections:{' '}
            <a href="mailto:resumebuilder.pulsestack@gmail.com" className="text-indigo-300 underline">
              resumebuilder.pulsestack@gmail.com
            </a>
            . A real person reads every email.
          </p>
        </div>

        <div className="mt-12">
          <Link href="/dashboard" className="btn-primary inline-block px-6 py-3">
            Check your resume free →
          </Link>
        </div>
      </div>
    </div>
  );
}
