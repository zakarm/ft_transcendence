import { backend } from '@/lib/backend';
import { deletePictures, playerOf } from '@/lib/pictures';
import { getText } from '@/lib/serverText';

const actions = ['anonymize', 'delete'];

/**
 * Passes a request to anonymize or delete an account to the back end, then deletes the pictures that the player
 * uploaded. The back end can't do that itself, because only this server has the keys of the picture store.
 */
export async function POST(req: Request) {
  const { action, ...proof } = await req.json().catch(() => ({}));
  if (!actions.includes(action)) return Response.json({ error: 'Unknown action.' }, { status: 400 });
  const authorization = req.headers.get('authorization') ?? '';

  let response: Response;
  try {
    response = await fetch(`${backend}/api/account/${action}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: authorization },
      body: JSON.stringify(proof),
      cache: 'no-store',
    });
  } catch (error) {
    return Response.json({ error: (await getText())('upload.unreachable') }, { status: 503 });
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) return Response.json(answer, { status: response.status });

  try {
    await deletePictures(playerOf(authorization), answer.pictures);
    return Response.json({ picturesDeleted: true });
  } catch (error) {
    // The account is already done, so this must not look like a failure of the whole request
    console.error('The pictures of a player could not be deleted', error);
    return Response.json({ picturesDeleted: false });
  }
}
