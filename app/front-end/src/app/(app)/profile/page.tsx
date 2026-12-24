import ServerData from '@/components/ServerData/ServerData';
import { careerPath, tabOf, tabPaths } from '@/lib/career';
import { titled } from '@/lib/pageTitle';
import MyProfile from './MyProfile';

export const generateMetadata = titled('nav.career');

export default async function ProfilePage({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  const tab = tabOf((await searchParams).tab);
  return (
    <ServerData
      load={(get, timeZone) =>
        Promise.all(['profile', careerPath(null), ...tabPaths(tab, null, timeZone)].map((path) => get(path)))
      }
    >
      <MyProfile />
    </ServerData>
  );
}
