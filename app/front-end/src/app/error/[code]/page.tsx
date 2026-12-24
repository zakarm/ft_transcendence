import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import { titled } from '@/lib/pageTitle';
import { errorCodes, type ErrorCode } from '@/lib/errors';

/** One page for each error, such as /error/503. The back end sends players here when a sign-in elsewhere fails. */
export const generateStaticParams = () => errorCodes.map((code) => ({ code }));

/** Any other code is an unknown page. */
export const dynamicParams = false;

interface Props {
  params: Promise<{ code: ErrorCode }>;
}

export const generateMetadata = async ({ params }: Props) => titled(`error.${(await params).code}.title`)();

export default async function ErrorPage({ params }: Props) {
  return <ErrorScreen code={(await params).code} fullscreen retry={false} />;
}
