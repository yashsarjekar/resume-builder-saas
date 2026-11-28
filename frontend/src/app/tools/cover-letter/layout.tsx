import { Metadata } from 'next';

// Public tool landing page — overrides the noindex set in tools/layout.tsx
export const metadata: Metadata = {
  title: 'Free AI Cover Letter Generator | Tailored to Any Job',
  description: 'Generate a personalized, professional cover letter in seconds. Paste the job description and get a tailored letter that highlights your most relevant experience.',
  alternates: { canonical: 'https://resumebuilder.pulsestack.in/tools/cover-letter' },
  robots: { index: true, follow: true },
  openGraph: {
    title: 'Free AI Cover Letter Generator | Tailored to Any Job',
    description: 'Generate a personalized, professional cover letter in seconds. Paste the job description and get a tailored letter that highlights your most relevant experience.',
    url: 'https://resumebuilder.pulsestack.in/tools/cover-letter',
    type: 'website',
  },
};

export default function CoverLetterLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
