import { ApiError } from '#lib/api.ts';
import type { HandleClientError } from '@sveltejs/kit/hooks';

/** Shows the message of the API when a page could not be loaded. */
export const handleError: HandleClientError = ({ kind, error }) => {
	if (error instanceof ApiError) return { message: error.message, status: error.status || 503 };
	if (kind === 'unknown') console.error(error);
};
