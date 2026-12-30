import { redirect } from '@sveltejs/kit';
import { call } from '$lib/server/api';
import { clearSession, getSession } from '$lib/server/session';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async (event) => {
	await call('/api/auth/logout', { method: 'POST', token: getSession(event) });
	clearSession(event);
	redirect(303, '/login');
};
