import ServerData from '@/components/ServerData/ServerData';
import Rankings from './Rankings';
import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('access.title.rankings');

export default function RankingsPage() {
  return (
    <ServerData load={(get) => get('leaderboard')}>
      <Rankings />
    </ServerData>
  );
}
