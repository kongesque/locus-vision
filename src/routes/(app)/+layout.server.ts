import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ cookies, locals }) => {
	return {
		sidebarOpen: cookies.get('sidebar:state') !== 'false',
		user: locals.user
	};
};
