import { fail, redirect, type RequestEvent } from '@sveltejs/kit';
import { call } from './api';
import { signIn } from './session';

export async function register(event: RequestEvent) {
	const data = await event.request.formData();
	const [name, email, password] = ['name', 'email', 'password'].map((key) =>
		String(data.get(key) ?? '')
	);

	const registered = await call('/api/auth/register', {
		method: 'POST',
		json: { name, email, password }
	});
	const failed = registered.ok ? await signIn(event, email, password) : registered;
	if (failed) return fail(failed.status, { error: failed.error, name, email });
	redirect(303, '/');
}
