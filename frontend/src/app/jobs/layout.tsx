import { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Remote Jobs with Instant ATS Match Score | Resume Builder AI',
  description: 'Search remote and on-site jobs across the US, UK, Canada, India and more — and see how well your resume matches each one with an instant AI ATS score.',
  alternates: { canonical: 'https://resumebuilder.pulsestack.in/jobs' },
  robots: { index: true, follow: true },
  openGraph: {
    title: 'Remote Jobs with Instant ATS Match Score',
    description: 'Find jobs and check your resume match score instantly.',
    url: 'https://resumebuilder.pulsestack.in/jobs',
    type: 'website',
  },
};

export default function JobsLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
