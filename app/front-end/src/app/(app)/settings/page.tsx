import Settings from '@/components/SettingsForm/Settings';
import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('access.title.settings');

export default function SettingsPage() {
  return <Settings />;
}
