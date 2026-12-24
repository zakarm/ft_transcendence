import { Fragment } from 'react';
import { t, type TextKey } from '@/lib/text';

interface Props {
  text: TextKey;
  /** What to put in place of each "{name}". Every language puts them where its grammar wants them. */
  values: Record<string, React.ReactNode>;
}

/** A sentence with something other than words inside it, such as keys or a link. */
export default function Phrase({ text, values }: Props) {
  // Every second part is a name
  return t(text)
    .split(/\{(\w+)\}/)
    .map((part, index) => <Fragment key={index}>{index % 2 ? values[part] : part}</Fragment>);
}

/** Keys of the keyboard, in the order they are given. */
export const Keys = ({ names }: { names: string[] }) => (
  <span dir="ltr">
    {names.map((name, index) => (
      <Fragment key={name}>
        {index > 0 && ' '}
        <kbd>{name}</kbd>
      </Fragment>
    ))}
  </span>
);
