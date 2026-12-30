import { fail, redirect } from '@sveltejs/kit';
import { call } from '$lib/server/api';
import { signIn } from '$lib/server/session';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const signup = await call<{ allow_signup: boolean }>('/api/auth/signup-status');
	return { allowSignup: signup.ok && signup.data.allow_signup };
};

export const actions: Actions = {
	default: async (event) => {
		const data = await event.request.formData();
		const email = String(data.get('email') ?? '');
		const password = String(data.get('password') ?? '');

		const failed = await signIn(event, email, password);
		if (failed) return fail(failed.status, { error: failed.error, email });
		redirect(303, '/');
	}
};
