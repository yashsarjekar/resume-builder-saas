import { Metadata } from 'next';

// Public tool landing page — overrides the noindex set in tools/layout.tsx
export const metadata: Metadata = {
  title: 'AI LinkedIn Profile Optimizer | Better Headline & Summary',
  description: 'Upload your LinkedIn PDF and get an AI-optimized headline, About section and skill recommendations tailored to your target role.',
  alternates: { canonical: 'https://resumebuilder.pulsestack.in/tools/linkedin' },
  robots: { index: true, follow: true },
  openGraph: {
    title: 'AI LinkedIn Profile Optimizer | Better Headline & Summary',
    description: 'Upload your LinkedIn PDF and get an AI-optimized headline, About section and skill recommendations tailored to your target role.',
    url: 'https://resumebuilder.pulsestack.in/tools/linkedin',
    type: 'website',
  },
};

export default function LinkedInLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
