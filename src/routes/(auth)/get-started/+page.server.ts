import { redirect } from '@sveltejs/kit';
import { call } from '$lib/server/api';
import { register } from '$lib/server/register';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const setup = await call<{ needs_setup: boolean }>('/api/auth/setup-status');
	if (setup.ok && !setup.data.needs_setup) redirect(303, '/login');
};

export const actions: Actions = { default: register };
