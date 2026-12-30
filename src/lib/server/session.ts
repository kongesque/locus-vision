import type { RequestEvent } from '@sveltejs/kit';
import { call } from './api';

const COOKIE = 'access_token';
const MAX_AGE = 60 * 60 * 24 * 30;

/** The API extends a session with each request. Setting the cookie again does the same for it. */
export function setSession({ cookies, url }: RequestEvent, token: string): void {
	cookies.set(COOKIE, token, {
		path: '/',
		httpOnly: true,
		sameSite: 'lax',
		secure: url.protocol === 'https:',
		maxAge: MAX_AGE
	});
}

export function getSession({ cookies }: RequestEvent): string | undefined {
	return cookies.get(COOKIE);
}

export function clearSession({ cookies }: RequestEvent): void {
	cookies.delete(COOKIE, { path: '/' });
}

/** Sets the cookie. Returns the failed result, or null. */
export async function signIn(event: RequestEvent, email: string, password: string) {
	const result = await call<{ access_token: string }>('/api/auth/login', {
		method: 'POST',
		json: { email, password },
		// Failed attempts are counted for each visitor, not for this server.
		headers: { 'X-Forwarded-For': event.getClientAddress() }
	});
	if (!result.ok) return result;
	setSession(event, result.data.access_token);
	return null;
}
