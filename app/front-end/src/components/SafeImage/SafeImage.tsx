import React, { useState } from 'react';

interface SafeImageProps {
  src?: string;
  alt?: string;
  fallback: string;
}

/** An image that shows the fallback when there is no source or it can't be loaded. */
const SafeImage: React.FC<SafeImageProps> = ({ src, alt = '', fallback }: SafeImageProps) => {
  const [broken, setBroken] = useState<string | null>(null);

  return <img src={src && src !== broken ? src : fallback} alt={alt} onError={() => src && setBroken(src)} />;
};

export default SafeImage;
