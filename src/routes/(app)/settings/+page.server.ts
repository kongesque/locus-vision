import { canEdit } from '$lib/permissions';
import { call } from '$lib/server/api';
import { getSession } from '$lib/server/session';
import type { Account, AppSettings } from '$lib/types';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	if (!canEdit(event.locals.user)) return { admin: null };

	const token = getSession(event);
	const [users, settings] = await Promise.all([
		call<Account[]>('/api/admin/users', { token }),
		call<AppSettings>('/api/admin/app-settings', { token })
	]);
	if (!users.ok || !settings.ok) return { admin: null };
	return { admin: { users: users.data, settings: settings.data } };
};
