import type { Rematch } from '@/lib/game/messages';
import { t } from '@/lib/text';

interface Props {
  rematch: Rematch;
  /** The seat of this player. */
  seat: number;
  rival: string;
  onAsk: () => void;
}

/** Another match starts as soon as both players asked for it. */
export default function RematchButton({ rematch, seat, rival, onAsk }: Props) {
  const { seats, isPossible } = rematch;
  const asked = seats.includes(seat);
  const wanted = !asked && seats.length > 0 && isPossible;
  const words = asked
    ? t('match.result.rematchAsked', { name: rival })
    : t(wanted ? 'match.result.rematchAccept' : 'match.result.rematch');

  return (
    <>
      <p role="status" style={{ width: '100%', margin: 0 }}>
        {!isPossible && t('match.result.gone', { name: rival })}
        {wanted && t('match.result.rematchWanted', { name: rival })}
      </p>
      {isPossible && (
        <button type="button" className="button hero" disabled={asked} onClick={onAsk} data-sound="confirm">
          {words}
        </button>
      )}
    </>
  );
}
