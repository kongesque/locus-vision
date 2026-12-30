import { redirect } from '@sveltejs/kit';
import { canEdit } from '$lib/permissions';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = ({ locals }) => {
	if (!canEdit(locals.user)) redirect(303, '/');
};
