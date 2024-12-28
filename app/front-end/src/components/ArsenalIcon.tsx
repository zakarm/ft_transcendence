interface Props {
  /** From attackIcons or orbs. */
  path: string;
  size?: number;
}

export default function ArsenalIcon({ path, size = 20 }: Props) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} fill="currentColor" fillRule="evenodd" aria-hidden>
      <path d={path} />
    </svg>
  );
}
