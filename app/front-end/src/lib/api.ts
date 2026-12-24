import Cookies from 'js-cookie';

export interface ApiResult<T> {
  ok: boolean;
  /** 0 when the server could not be reached. */
  status: number;
  data: T | null;
}

/* Calls the back end as the signed-in player. It never throws: check `ok`. */
export default async function api<T = Record<string, unknown>>(
  path: string,
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' = 'GET',
  body?: unknown,
): Promise<ApiResult<T>> {
  try {
    const response = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${Cookies.get('access')}`,
        'X-CSRFToken': Cookies.get('csrftoken') || '',
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    return { ok: response.ok, status: response.status, data: await response.json().catch(() => null) };
  } catch (error) {
    return { ok: false, status: 0, data: null };
  }
}
