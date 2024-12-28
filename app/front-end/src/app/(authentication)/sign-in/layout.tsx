import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('access.title.signIn');

export default function SignInLayout({ children }: { children: React.ReactNode }) {
  return children;
}
