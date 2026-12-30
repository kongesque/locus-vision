import { api } from '#lib/api.ts';
import { canEdit } from '#lib/permissions.ts';
import type { Account, AppSettings } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, parent }) => {
	const { user } = await parent();
	if (!canEdit(user)) return {};
	const [users, settings] = await Promise.all([
		api<Account[]>('/api/admin/users', { fetch }),
		api<AppSettings>('/api/admin/app-settings', { fetch })
	]);
	return { admin: { users, settings } };
};
