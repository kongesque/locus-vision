import { error, redirect, type Handle } from '@sveltejs/kit';
import { UNREACHABLE } from '$lib/error-detail';
import { call } from '$lib/server/api';
import { clearSession, getSession, setSession } from '$lib/server/session';
import type { User } from '$lib/types';

const SIGNED_OUT_PAGES = ['/login', '/signup', '/get-started'];

export const handle: Handle = async ({ event, resolve }) => {
	const { locals, url } = event;
	locals.user = null;
	if (url.pathname === '/logout') return resolve(event);

	const token = getSession(event);
	if (token) {
		const me = await call<User>('/api/auth/me', { token });
		if (me.ok) {
			locals.user = me.data;
			if (!event.isDataRequest) setSession(event, token);
		} else if (me.status === 401) {
			clearSession(event);
		} else {
			error(503, UNREACHABLE);
		}
	}

	const signedOutPage = SIGNED_OUT_PAGES.includes(url.pathname);
	if (locals.user && signedOutPage) redirect(303, '/');
	if (!locals.user && !signedOutPage) {
		const setup = await call<{ needs_setup: boolean }>('/api/auth/setup-status');
		if (!setup.ok) error(503, UNREACHABLE);
		redirect(303, setup.data.needs_setup ? '/get-started' : '/login');
	}

	return resolve(event);
};
