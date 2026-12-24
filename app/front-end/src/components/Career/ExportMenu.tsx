import { Fragment } from 'react';
import Dropdown from 'react-bootstrap/Dropdown';
import { FaDownload } from 'react-icons/fa6';
import { toast } from 'react-toastify';
import api from '@/lib/api';
import { t } from '@/lib/text';

interface Report {
  username: string;
  matches: {
    opponent: string | null;
    score: number;
    opponent_score: number;
    date: string;
    result: 'WIN' | 'LOSS';
  }[];
  /** The month, the day and the minutes. */
  minutes_per_day: [number, number, number][];
}

const periods = ['day', 'month', 'year'] as const;

/* What each file holds. The columns have the same names in every language, for the programs that read them. */
const files = {
  matches: ({ username, matches }: Report) => [
    ['Player', 'Opponent', 'Score', 'Opponent score', 'Date', 'Result'],
    ...matches.map((match) => [username, match.opponent, match.score, match.opponent_score, match.date, match.result]),
  ],
  minutes: ({ minutes_per_day }: Report) => [
    ['day', 'month', 'minutes'],
    ...minutes_per_day.map(([month, day, minutes]) => [day, month, minutes]),
  ],
};

type File = keyof typeof files;

function save(rows: unknown[][], name: string) {
  const url = URL.createObjectURL(
    new Blob([rows.map((row) => row.join(',')).join('\n')], { type: 'text/csv;charset=utf-8;' }),
  );
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

/** Saves your own matches, or the minutes you played, as a table. */
export default function ExportMenu() {
  const download = async (file: File, period: (typeof periods)[number]) => {
    const { ok, data } = await api<Report>('game-stats-report', 'POST', { period });
    if (!ok || !data) return void toast.error(t('problem.failed'));
    const rows = files[file](data);
    if (rows.length === 1) toast.info(t(file === 'matches' ? 'career.export.noMatches' : 'career.export.noMinutes'));
    else save(rows, `val-pong-${file}-${period}.csv`);
  };

  return (
    <Dropdown align="end">
      <Dropdown.Toggle as="button" type="button" bsPrefix="button quiet small">
        <FaDownload aria-hidden />
        {t('career.export.title')}
      </Dropdown.Toggle>
      <Dropdown.Menu popperConfig={{ strategy: 'fixed' }} renderOnMount>
        {(Object.keys(files) as File[]).map((file) => (
          <Fragment key={file}>
            <Dropdown.Header>{t(`career.export.${file}`)}</Dropdown.Header>
            {periods.map((period) => (
              <Dropdown.Item key={period} as="button" type="button" onClick={() => download(file, period)}>
                {t(`career.export.${period}`)}
              </Dropdown.Item>
            ))}
          </Fragment>
        ))}
      </Dropdown.Menu>
    </Dropdown>
  );
}
