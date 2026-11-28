import { Metadata } from 'next';

// Default for app-only tools (interview, portfolio). Public tools
// (cover-letter, keywords, linkedin) override this in their own layout.
export const metadata: Metadata = {
  robots: {
    index: false,
    follow: true,
  },
};

export default function ToolsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
