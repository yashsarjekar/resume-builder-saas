import { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Pricing Plans | Resume Builder - Free, Starter & Pro',
  description: 'Start free. Upgrade with a one-time job-hunt pass: Starter from ₹99 / $5 and Pro from ₹199 / $9 for 30 days. No subscription, no auto-renewal.',
  keywords: [
    'resume builder pricing',
    'AI resume builder cost',
    'resume builder subscription',
    'professional resume plans',
    'ATS resume pricing India',
  ],
  alternates: {
    canonical: 'https://resumebuilder.pulsestack.in/pricing',
  },
  openGraph: {
    title: 'Pricing Plans | Resume Builder',
    description: 'Start free, then pick a one-time job-hunt pass from ₹99 / $5. No auto-renewal.',
    type: 'website',
    locale: 'en_IN',
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function PricingLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
