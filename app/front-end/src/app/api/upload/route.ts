import { backend } from '@/lib/backend';
import { playerOf, uploadPicture } from '@/lib/pictures';
import { getText } from '@/lib/serverText';
import type { TextKey } from '@/lib/translate';

// Cloudinary's free plan refuses images over 10 MB. Base64 makes a file a third longer.
const maxLength = Math.ceil((10 * 1024 * 1024 * 4) / 3) + 100;
const imageData = /^data:image\/(png|jpe?g|gif|webp);base64,/;

const fail = async (error: TextKey, status: number) => Response.json({ error: (await getText())(error) }, { status });

/** The number of the signed-in player, or null. */
async function getPlayer(req: Request) {
  const token = req.headers.get('authorization')?.match(/^Bearer (.+)$/)?.[1];
  if (!token) return null;
  const response = await fetch(`${backend}/api/verify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token }),
    cache: 'no-store',
  });
  return response.ok ? playerOf(token) : null;
}

async function POST(req: Request) {
  let player: number | null;
  try {
    player = await getPlayer(req);
  } catch (error) {
    return fail('upload.unreachable', 503);
  }
  if (player === null) return fail('upload.signIn', 401);

  if (Number(req.headers.get('content-length')) > maxLength + 100) return fail('upload.tooLarge', 413);
  const { file } = await req.json().catch(() => ({}));
  // Cloudinary would also accept an address and download whatever is there.
  if (typeof file !== 'string' || !imageData.test(file)) return fail('upload.format', 400);
  if (file.length > maxLength) return fail('upload.tooLarge', 413);

  try {
    return Response.json({ url: await uploadPicture(file, player) }, { status: 201 });
  } catch (error) {
    return fail('upload.failed', 502);
  }
}

export { POST };
