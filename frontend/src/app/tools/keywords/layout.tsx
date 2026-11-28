import { Metadata } from 'next';

// Public tool landing page — overrides the noindex set in tools/layout.tsx
export const metadata: Metadata = {
  title: 'Free ATS Keyword Extractor | Find Resume Keywords from Any Job',
  description: 'Paste any job description to extract the exact skills, tools and qualifications ATS systems and recruiters look for — then add them to your resume.',
  alternates: { canonical: 'https://resumebuilder.pulsestack.in/tools/keywords' },
  robots: { index: true, follow: true },
  openGraph: {
    title: 'Free ATS Keyword Extractor | Find Resume Keywords from Any Job',
    description: 'Paste any job description to extract the exact skills, tools and qualifications ATS systems and recruiters look for — then add them to your resume.',
    url: 'https://resumebuilder.pulsestack.in/tools/keywords',
    type: 'website',
  },
};

export default function KeywordsLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
