import { errorDetail, UNREACHABLE } from './error-detail';

const TIMEOUT_MS = 30_000;

export class ApiError extends Error {
	constructor(
		message: string,
		readonly status = 0
	) {
		super(message);
	}
}

interface Options {
	method?: string;
	json?: unknown;
	form?: FormData;
	/** For answers that take long, such as large files. */
	noTimeout?: boolean;
	/** A 401 answer is about a wrong password, not about the session. */
	checksPassword?: boolean;
}

async function toError(response: Response, checksPassword = false): Promise<ApiError> {
	if (response.status === 401 && !checksPassword) window.location.assign('/login');
	return new ApiError(await errorDetail(response), response.status);
}

async function request(path: string, options: Options): Promise<Response> {
	const { method, json, form, noTimeout, checksPassword } = options;
	const response = await fetch(path, {
		method,
		headers: json === undefined ? undefined : { 'Content-Type': 'application/json' },
		body: json === undefined ? form : JSON.stringify(json),
		signal: noTimeout ? undefined : AbortSignal.timeout(TIMEOUT_MS)
	}).catch(() => {
		throw new ApiError(UNREACHABLE);
	});
	if (!response.ok) throw await toError(response, checksPassword);
	return response;
}

/** Calls the API and returns the JSON answer. Throws an ApiError. */
export async function api<T = unknown>(path: string, options: Options = {}): Promise<T> {
	const response = await request(path, options);
	return response.json().catch(() => {
		throw new ApiError(UNREACHABLE);
	});
}

/** Like `api`, for answers that are saved as a file or read in parts. */
export function apiResponse(path: string): Promise<Response> {
	return request(path, { noTimeout: true });
}

/** Sends a form with a large file. `onprogress` gets 0 to 100. */
export function upload<T>(
	path: string,
	form: FormData,
	onprogress: (percent: number) => void,
	signal: AbortSignal
): Promise<T> {
	const xhr = new XMLHttpRequest();
	return new Promise((resolve, reject) => {
		xhr.open('POST', path);
		xhr.upload.onprogress = (e) => {
			if (e.lengthComputable) onprogress(Math.floor((e.loaded / e.total) * 100));
		};
		signal.onabort = () => xhr.abort();
		xhr.onabort = () => reject(new ApiError('The upload was stopped'));
		xhr.onerror = () => reject(new ApiError(UNREACHABLE));
		xhr.onload = async () => {
			const response = new Response(xhr.responseText, { status: xhr.status });
			if (response.ok) resolve(await response.json());
			else reject(await toError(response));
		};
		xhr.send(form);
	});
}

export function errorMessage(error: unknown): string {
	return error instanceof Error ? error.message : String(error);
}
