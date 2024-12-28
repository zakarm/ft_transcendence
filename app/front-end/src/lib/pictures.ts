import { backend } from '@/lib/backend';
import { v2 as cloudinary } from 'cloudinary';

/** Only for the Next.js server, which holds the Cloudinary keys. */
cloudinary.config({
  cloud_name: process.env.CLOUDINARY_CLOUD_NAME,
  api_secret: process.env.CLOUDINARY_API_SECRET,
  api_key: process.env.CLOUDINARY_API_KEY,
  secure: true,
});

const folder = 'profile';

/**
 * Marks the pictures of one player, to find them again when they delete their account. The back end's name is part
 * of it because a local copy of the game can share the Cloudinary account, and has its own player number 1.
 */
const tagOf = (player: number) => `player-${new URL(backend).hostname.replace(/[^a-z0-9]/gi, '-')}-${player}`;

/** The player an access token belongs to. Only for a token that the back end has just accepted. */
export function playerOf(token: string): number {
  return JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString()).user_id;
}

export async function uploadPicture(file: string, player: number) {
  const { secure_url } = await cloudinary.uploader.upload(file, {
    upload_preset: 'ml_default',
    invalidate: true,
    resource_type: 'image',
    folder,
    use_filename: true,
    tags: [tagOf(player)],
  });
  return secure_url;
}

/** The name of one of our own uploads in Cloudinary, or null for a picture from anywhere else. */
function publicId(address: string) {
  const start = `https://res.cloudinary.com/${process.env.CLOUDINARY_CLOUD_NAME}/image/upload/`;
  if (!address.startsWith(start)) return null;
  const path = address.slice(start.length).replace(/^v\d+\//, '');
  return path.startsWith(`${folder}/`) ? decodeURIComponent(path.replace(/\.\w+$/, '')) : null;
}

/** Deletes everything a player uploaded. `addresses` adds pictures from before uploads were marked. */
export async function deletePictures(player: number, addresses: string[]) {
  // Without an account there can't be uploads
  if (!process.env.CLOUDINARY_CLOUD_NAME) return;
  const names = addresses.map(publicId).filter((name): name is string => name !== null);
  await Promise.all([
    cloudinary.api.delete_resources_by_tag(tagOf(player), { invalidate: true }),
    ...names.map((name) => cloudinary.uploader.destroy(name, { invalidate: true })),
  ]);
}
