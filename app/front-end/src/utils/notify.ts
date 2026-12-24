import { toast } from 'react-toastify';
import { t } from '@/lib/text';

/* Several requests can fail together, so each of these shows once */
export const sessionExpired = () => toast.error(t('problem.session'), { toastId: 'session' });

export const serverUnreachable = () => toast.error(t('problem.server'), { toastId: 'server' });
