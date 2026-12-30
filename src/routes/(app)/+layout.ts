import { redirect } from '@sveltejs/kit';
import { api, ApiError } from '#lib/api.ts';
import type { User } from '#lib/types.ts';
import type { LayoutLoad } from './$types';

export const load: LayoutLoad = async ({ fetch }) => {
	try {
		return { user: await api<User>('/api/auth/me', { fetch, stayOn401: true }) };
	} catch (error) {
		if (error instanceof ApiError && error.status === 401) redirect(307, '/login');
		throw error;
	}
};
