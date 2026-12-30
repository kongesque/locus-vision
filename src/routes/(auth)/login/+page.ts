import { redirect } from '@sveltejs/kit';
import { api } from '#lib/api.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	const [setup, signup] = await Promise.all([
		api<{ needs_setup: boolean }>('/api/auth/setup-status', { fetch }),
		api<{ allow_signup: boolean }>('/api/auth/signup-status', { fetch })
	]);
	if (setup.needs_setup) redirect(307, '/get-started');
	return { allowSignup: signup.allow_signup };
};
