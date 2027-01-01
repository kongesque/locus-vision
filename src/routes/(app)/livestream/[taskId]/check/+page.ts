import { redirect } from '@sveltejs/kit';
import { canEdit } from '#lib/permissions.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ parent }) => {
	const { user } = await parent();
	if (!canEdit(user)) redirect(307, '/');
};
