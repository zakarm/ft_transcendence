import type { Rank } from '@/lib/ranks';
import type { Tier } from '@/lib/ranks';
import styles from './RankEmblem.module.css';

/* Every tier keeps the shape of the one below and adds to it: feathers, then points on the crown, then a halo. */
const looks: Record<
  Tier,
  { light: string; base: string; dark: string; core: string; feathers: number; crown: number }
> = {
  bronze: { light: '#e8b48c', base: '#a8683f', dark: '#4d2a1a', core: '#2a1712', feathers: 0, crown: 0 },
  silver: { light: '#f2f5fb', base: '#a3abbf', dark: '#4b5266', core: '#1d2231', feathers: 1, crown: 0 },
  gold: { light: '#fff0c2', base: '#d3a548', dark: '#6b4a17', core: '#2b1f0f', feathers: 2, crown: 1 },
  platinum: { light: '#dcfff6', base: '#4fc4ae', dark: '#17564f', core: '#0c2a2b', feathers: 3, crown: 1 },
  diamond: { light: '#e2f0ff', base: '#6aa2f7', dark: '#28408f', core: '#121b3f', feathers: 4, crown: 3 },
  master: { light: '#ffe3e0', base: '#ff4755', dark: '#7d1230', core: '#2c0716', feathers: 5, crown: 5 },
};

const unranked = { light: '#7b819c', base: '#565d7d', dark: '#2f3449', core: '#161625', feathers: 0, crown: 0 };

/* The right wing, from the lowest feather up. The left one is its mirror image. */
const feathers = [
  'M83 80 L99 74 L106 80 L84 92 Z',
  'M85 71 L107 60 L114 66 L85 83 Z',
  'M86 61 L112 45 L119 50 L86 74 Z',
  'M86 51 L113 30 L120 34 L86 64 Z',
  'M85 42 L109 16 L117 19 L85 54 Z',
];

const crowns: Record<number, string> = {
  0: '',
  1: 'M52 21 L60 6 L68 21 L60 26 Z',
  3: 'M42 25 L40 11 L51 18 L60 2 L69 18 L80 11 L78 25 L60 16 Z',
  5: 'M36 28 L28 11 L42 17 L45 5 L54 13 L60 -3 L66 13 L75 5 L78 17 L92 11 L84 28 L60 15 Z',
};

interface Props {
  /** Null before the first ranked match. */
  rank: Pick<Rank, 'tier' | 'division'> | null;
  className?: string;
}

/** The emblem of a rank, drawn here. Its width is "--size". Name the rank beside it: the picture says nothing aloud. */
export default function RankEmblem({ rank, className = '' }: Props) {
  const tier = rank?.tier ?? 'none';
  const look = rank ? looks[rank.tier] : unranked;
  const metal = `emblem-${tier}`;
  const shade = `emblem-${tier}-shade`;
  const pips = rank?.division ? 4 - rank.division : 0;

  return (
    <svg className={`${styles.emblem} ${className}`} viewBox="0 -6 120 126" aria-hidden>
      <defs>
        <linearGradient id={metal} x1="0" y1="0" x2="0.7" y2="1">
          <stop offset="0" stopColor={look.light} />
          <stop offset="0.45" stopColor={look.base} />
          <stop offset="1" stopColor={look.dark} />
        </linearGradient>
        <radialGradient id={shade} cx="0.5" cy="0.35" r="0.75">
          <stop offset="0" stopColor={look.dark} />
          <stop offset="1" stopColor={look.core} />
        </radialGradient>
      </defs>

      {tier === 'master' && (
        <path
          d="M60 -4 L118 28 V88 L60 120 L2 88 V28 Z"
          fill="none"
          stroke={look.base}
          strokeWidth="1"
          strokeDasharray="18 6"
          opacity="0.6"
        />
      )}
      {['', 'matrix(-1 0 0 1 120 0)'].map((transform) => (
        <g key={transform} transform={transform} fill={`url(#${metal})`} stroke={look.core} strokeWidth="1.2">
          {feathers.slice(0, look.feathers).map((path) => (
            <path key={path} d={path} />
          ))}
        </g>
      ))}

      {/* The shield: a hexagon with a lit and a shaded side */}
      <path d="M60 14 L92 32 V76 L60 106 L28 76 V32 Z" fill={`url(#${metal})`} stroke={look.core} strokeWidth="1.5" />
      <path d="M60 14 L92 32 V76 L60 106 Z" fill={look.dark} opacity="0.35" />
      <path d="M60 22 L85 36 V73 L60 96 L35 73 V36 Z" fill={`url(#${shade})`} stroke={look.light} strokeWidth="0.8" />

      {/* Two paddles, crossed behind the ball */}
      {rank && (
        <g>
          <path d="M42 40 h8 L70 74 h-8 Z" fill={look.light} />
          <path d="M78 40 h-8 L50 74 h8 Z" fill={look.base} stroke={look.core} strokeWidth="1" />
          <circle cx="60" cy="41" r="5" fill={look.light} />
        </g>
      )}
      {!rank && <path d="M50 58 h20" stroke={look.light} strokeWidth="4" />}
      {crowns[look.crown] && (
        <path d={crowns[look.crown]} fill={`url(#${metal})`} stroke={look.core} strokeWidth="1.2" />
      )}

      {/* One gem for each division climbed */}
      {Array.from({ length: pips }, (_, index) => {
        const x = 60 + (index - (pips - 1) / 2) * 15;
        return (
          <path
            key={index}
            d={`M${x} 102 l6.5 7 l-6.5 7 l-6.5 -7 Z`}
            fill={look.light}
            stroke={look.core}
            strokeWidth="1.5"
          />
        );
      })}
    </svg>
  );
}
