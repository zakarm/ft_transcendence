'use client';

import '@/styles';
import Cookies from 'js-cookie';
import { languageCookie, languages, pickLanguage } from '@/lib/languages';

/* The root layout is what brings the words of the other screens, so these few come along with the page. */
const words = {
  en: ['This page stopped working', 'Something went wrong on our side. Try again in a moment.', 'Try again'],
  fr: [
    'Cette page ne fonctionne plus',
    'Un problème est survenu de notre côté. Réessayez dans un instant.',
    'Réessayer',
  ],
  ar: ['توقفت هذه الصفحة عن العمل', 'حدث خطأ من جهتنا. أعد المحاولة بعد لحظات.', 'أعد المحاولة'],
};

/** Replaces the whole document when the root layout itself fails. */
export default function GlobalError() {
  const accepted = typeof navigator === 'undefined' ? null : navigator.languages.join(',');
  const language = pickLanguage(Cookies.get(languageCookie), accepted);
  const [title, message, retry] = words[language];

  return (
    <html lang={language} dir={languages[language].direction} data-bs-theme="dark">
      <body>
        <div className="page" role="alert">
          <h1 className="page-title">{title}</h1>
          <p>{message}</p>
          <button type="button" className="button" onClick={() => window.location.reload()}>
            {retry}
          </button>
        </div>
      </body>
    </html>
  );
}
