import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('access.title.signUp');

export default function SignUpLayout({ children }: { children: React.ReactNode }) {
  return children;
}
