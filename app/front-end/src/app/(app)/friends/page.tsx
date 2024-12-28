import Friends from '@/components/Friends/Friends';
import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('access.title.friends');

export default function FriendsPage() {
  return <Friends />;
}
