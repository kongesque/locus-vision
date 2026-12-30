import { redirect } from '@sveltejs/kit';
import { api } from '#lib/api.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	const signup = await api<{ allow_signup: boolean }>('/api/auth/signup-status', { fetch });
	if (!signup.allow_signup) redirect(307, '/login');
};
