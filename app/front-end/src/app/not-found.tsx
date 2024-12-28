import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('error.404.title');

export default function NotFound() {
  return <ErrorScreen code="404" fullscreen />;
}
