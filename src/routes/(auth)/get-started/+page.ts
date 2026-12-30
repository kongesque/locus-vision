import { redirect } from '@sveltejs/kit';
import { api } from '#lib/api.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	const setup = await api<{ needs_setup: boolean }>('/api/auth/setup-status', { fetch });
	if (!setup.needs_setup) redirect(307, '/login');
};
