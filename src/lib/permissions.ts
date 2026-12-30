import type { User } from './types.ts';

/** Viewers can look at everything, but only admins add, change and delete. */
export function canEdit(user: Pick<User, 'role'>): boolean {
	return user.role === 'admin';
}
