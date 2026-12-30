import type { User } from './types';

/** Viewers can look at everything, but only admins add, change and delete. */
export function canEdit(user: Pick<User, 'role'> | null | undefined): boolean {
	return user?.role === 'admin';
}
