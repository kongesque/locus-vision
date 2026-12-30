import type { PageServerLoad } from './$types';

export const load: PageServerLoad = ({ cookies }) => {
	const columns = Number(cookies.get('livestream_cols'));
	return { columns: columns >= 1 && columns <= 6 ? columns : 3 };
};
