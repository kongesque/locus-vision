import { env } from '$env/dynamic/private';
import { errorDetail, UNREACHABLE } from '$lib/error-detail';

const API_BASE = env.LOCUS_API_URL || 'http://127.0.0.1:8000';

type Result<T> = { ok: true; data: T } | { ok: false; status: number; error: string };

interface Options {
	method?: string;
	json?: unknown;
	token?: string;
	headers?: Record<string, string>;
}

/** Calls the API from the web server. Does not throw: status 503 means it did not answer. */
export async function call<T>(
	path: string,
	{ method, json, token, headers: extra }: Options = {}
): Promise<Result<T>> {
	const headers = new Headers(extra);
	if (json !== undefined) headers.set('Content-Type', 'application/json');
	if (token) headers.set('Authorization', `Bearer ${token}`);
	try {
		const response = await fetch(API_BASE + path, { method, headers, body: JSON.stringify(json) });
		if (!response.ok) {
			return { ok: false, status: response.status, error: await errorDetail(response) };
		}
		return { ok: true, data: await response.json() };
	} catch {
		return { ok: false, status: 503, error: UNREACHABLE };
	}
}
