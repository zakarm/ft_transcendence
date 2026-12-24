import { toast } from 'react-toastify';
import { hasText, t, type TextKey } from '@/lib/text';

const wholeMessage = ['error', 'detail', 'message', 'non_field_errors'];

/** The name of a field as the forms show it. */
export const fieldName = (key: string) => {
  const name = `field.${key === 'email' ? 'email_name' : key}` as TextKey;
  return hasText(name) ? t(name) : key.replace(/_/g, ' ');
};

/* Shows the errors of an API response. A field holds either one message or a list of them. */
export default function showErrors(errors: Record<string, unknown>) {
  Object.entries(errors).forEach(([key, value]) => {
    [value].flat().forEach((message) => {
      toast.error(
        wholeMessage.includes(key)
          ? `${message}`
          : t('field.problem', { field: fieldName(key), message: `${message}` }),
      );
    });
  });
}
