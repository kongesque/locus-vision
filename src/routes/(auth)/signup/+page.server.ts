import { redirect } from '@sveltejs/kit';
import { call } from '$lib/server/api';
import { register } from '$lib/server/register';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const signup = await call<{ allow_signup: boolean }>('/api/auth/signup-status');
	if (signup.ok && !signup.data.allow_signup) redirect(303, '/login');
};

export const actions: Actions = { default: register };
