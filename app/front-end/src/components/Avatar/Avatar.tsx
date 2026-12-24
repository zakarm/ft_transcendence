'use client';

import { useState } from 'react';

const defaultPicture = '/assets/images/gameProfiles/default_profile.png';

interface Props extends Omit<React.ImgHTMLAttributes<HTMLImageElement>, 'src'> {
  src?: string | null;
}

/** A player's picture. Shows the default one when there is none or it can't be loaded. */
export default function Avatar({ src, alt = '', className = 'avatar', ...rest }: Props) {
  const [broken, setBroken] = useState<string | null>(null);
  const picture = src && src !== broken ? src : defaultPicture;

  return <img {...rest} className={className} src={picture} alt={alt} onError={() => src && setBroken(src)} />;
}
