import '@/styles';
import type { Metadata, Viewport } from 'next';
import Announcer from '@/components/Announcer';
import InterfaceSounds from '@/components/InterfaceSounds';
import LanguageProvider from '@/components/LanguageProvider';
import Hints from '@/components/Hints/Hints';
import Music from '@/components/Music';
import ToastProvider from '@/components/ToastProvider';
import { gameName } from '@/lib/brand';
import { languages } from '@/lib/languages';
import { motionScript } from '@/lib/motionScript';
import { getLanguage, getText } from '@/lib/serverText';

export const generateMetadata = async (): Promise<Metadata> => ({
  title: gameName,
  description: (await getText())('landing.description'),
});

/** Colors the browser's own bars on phones, like --bg. */
export const viewport: Viewport = { themeColor: '#0d0d17' };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const { language, texts } = await getLanguage();
  return (
    <html lang={language} dir={languages[language].direction} data-bs-theme="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: motionScript }} />
        <link rel="icon" href="/assets/images/icons/LOGO.svg" sizes="any" />
      </head>
      <body>
        <LanguageProvider language={language} texts={texts}>
          <ToastProvider children={children} />
          <Hints />
          <Announcer />
          <InterfaceSounds />
          <Music />
        </LanguageProvider>
      </body>
    </html>
  );
}
