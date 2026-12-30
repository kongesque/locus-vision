export const UNREACHABLE = 'The server is not reachable';

/** The message of a failed API response. */
export async function errorDetail(response: Response): Promise<string> {
	const body = await response.json().catch(() => null);
	const detail = Array.isArray(body?.detail) ? body.detail[0]?.msg : body?.detail;
	if (typeof detail === 'string' && detail) return detail.replace(/^Value error, /, '');
	if ([502, 503, 504].includes(response.status)) return UNREACHABLE;
	return `The server answered with error ${response.status}.`;
}
