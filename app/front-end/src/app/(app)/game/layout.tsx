import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('access.title.play');

export default function GameLayout({ children }: { children: React.ReactNode }) {
  return children;
}
