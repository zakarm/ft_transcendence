import ServerData from '@/components/ServerData/ServerData';
import { resultsPath } from '@/lib/game/results';
import Results from './Results';
import { titled } from '@/lib/pageTitle';

export const generateMetadata = titled('tournament.results');

export default async function ResultsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <ServerData load={(get) => get(resultsPath(id))}>
      <Results id={id} />
    </ServerData>
  );
}
