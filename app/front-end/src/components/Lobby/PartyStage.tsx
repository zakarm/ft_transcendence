import { IoAdd, IoClose } from 'react-icons/io5';
import { FaCrown } from 'react-icons/fa6';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import Avatar from '@/components/Avatar/Avatar';
import { characterOf, characters } from '@/lib/game/characters';
import { Against, ladderOf, Member, Mode, modes, Party } from '@/lib/party';
import { rankName } from '@/lib/ranks';
import { t } from '@/lib/text';
import styles from './PartyStage.module.css';

interface Props {
  mode: Mode;
  members: Member[];
  you: number;
  /** Null while the player is alone. */
  host: number | null;
  invited: Party['invited'];
  /** Who sits in the free seat, unless it is for somebody online. */
  rival: Exclude<Against, 'online'> | null;
  canInvite: boolean;
  isHost: boolean;
  onRemove: (id: number) => void;
  onChange: () => void;
  onInvite: () => void;
  /** Beside the banners: what to play, and the button that starts it all. */
  children: React.ReactNode;
}

const rivalImages = {
  computer: '/assets/images/players/player-4.jpg',
  local: '/assets/images/art/local.jpg',
};

/** One banner for every player that the mode has a place for, hanging in the hall. */
export default function PartyStage(props: Props) {
  const { mode, members, you, host, invited, rival, canInvite, isHost, onRemove, onChange, onInvite, children } = props;
  const places = Math.max(modes[mode].size, members.length);
  const pending = invited.slice(0, places - members.length);
  const rivals = rival && !pending.length ? [rival] : [];
  const free = places - members.length - pending.length - rivals.length;
  const owner = members.find(({ id }) => id === host);

  return (
    <section className={styles.stage} aria-labelledby="party-title">
      <img className={styles.hall} src="/assets/images/art/arena.jpg" alt="" />
      <h2 id="party-title" className="visually-hidden">
        {owner && owner.id !== you ? t('lobby.partyOf', { name: owner.name }) : t('lobby.party')}
      </h2>
      <ul className={styles.banners} data-places={places}>
        {members.map((member) => (
          <Banner
            key={member.id}
            member={member}
            game={ladderOf(mode)}
            isYou={member.id === you}
            isHost={member.id === host}
            onRemove={isHost && member.id !== you ? () => onRemove(member.id) : undefined}
            onChange={onChange}
          />
        ))}
        {pending.map(({ id, name }) => (
          <li key={`invited-${id}`} className={`${styles.banner} ${styles.pending}`}>
            <span className={styles.empty}>
              <span className={styles.pulse} aria-hidden />
              <strong className="truncate">{name}</strong>
              <span>{t('lobby.waiting')}</span>
            </span>
            {isHost && (
              <button
                type="button"
                className={`icon-button ${styles.remove}`}
                aria-label={t('lobby.cancelInvite', { name })}
                onClick={() => onRemove(id)}
                data-sound="back"
              >
                <IoClose />
              </button>
            )}
          </li>
        ))}
        {rivals.map((id) => (
          <li key={id} className={`${styles.banner} ${styles.rival}`}>
            <img className={styles.portrait} src={rivalImages[id]} alt="" />
            <div className={styles.plate}>
              <strong>{id === 'local' ? t('common.playerNumber', { number: 2 }) : t(`lobby.against.${id}`)}</strong>
              <span>{t(`lobby.rival.${id}`)}</span>
            </div>
          </li>
        ))}
        {Array.from({ length: free }, (_, index) => (
          <li key={`free-${index}`} className={`${styles.banner} ${styles.free}`}>
            <button type="button" className={styles.empty} disabled={!canInvite} onClick={onInvite}>
              <IoAdd aria-hidden />
              <span>{t('lobby.inviteSlot')}</span>
              <span className={styles.invite}>{t('lobby.invite')}</span>
            </button>
          </li>
        ))}
      </ul>
      {children}
    </section>
  );
}

interface BannerProps {
  member: Member;
  game: keyof Member['crests'];
  isYou: boolean;
  isHost: boolean;
  onRemove?: () => void;
  onChange: () => void;
}

function Banner({ member, game, isYou, isHost, onRemove, onChange }: BannerProps) {
  const { id, name, state } = member;
  const character = characterOf(member.character) ?? characters[id % characters.length];
  const rank = member.crests[game];

  return (
    <li
      className={`${styles.banner} ${isYou ? styles.you : ''} ${state === 'here' ? '' : styles.absent}`}
      style={{ '--color': character.color } as React.CSSProperties}
    >
      <img key={character.id} className={styles.portrait} src={character.image} alt="" />
      {isHost && (
        <span className={styles.host}>
          <FaCrown aria-hidden /> {t('lobby.host')}
        </span>
      )}
      {onRemove && (
        <button
          type="button"
          className={`icon-button ${styles.remove}`}
          aria-label={t('lobby.remove', { name })}
          onClick={onRemove}
          data-sound="back"
        >
          <IoClose />
        </button>
      )}
      <div className={styles.plate}>
        <RankEmblem rank={rank} className={styles.emblem} />
        <span className={styles.player}>
          <Avatar src={member.image_url} width={26} height={26} />
          <strong className="truncate">{name}</strong>
        </span>
        <span className={rank && state === 'here' ? 'honor' : styles.unranked}>
          {state === 'here' ? rankName(rank) : t(`lobby.${state}`)}
        </span>
        {isYou && (
          <button type="button" className={styles.change} onClick={onChange}>
            {t('lobby.change')}
          </button>
        )}
      </div>
    </li>
  );
}
