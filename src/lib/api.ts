const UNREACHABLE = 'The server is not reachable';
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
	/** Sent as it is */
	file?: File;
	/** For answers that take long, such as large files. */
	noTimeout?: boolean;
	signal?: AbortSignal;
	/** Do not go to the sign-in page after a 401 answer, for example about a wrong password. */
	stayOn401?: boolean;
	/** The one that a `load` function gets */
	fetch?: typeof fetch;
}

/** The message of a failed API response. */
export async function errorDetail(response: Response): Promise<string> {
	const body = await response.json().catch(() => null);
	const detail = Array.isArray(body?.detail) ? body.detail[0]?.msg : body?.detail;
	if (typeof detail === 'string' && detail) return detail.replace(/^Value error, /, '');
	if ([502, 503, 504].includes(response.status)) return UNREACHABLE;
	return `The server answered with error ${response.status}.`;
}

async function toError(response: Response, stayOn401 = false): Promise<ApiError> {
	if (response.status === 401 && !stayOn401) window.location.assign('/login');
	return new ApiError(await errorDetail(response), response.status);
}

async function request(path: string, options: Options): Promise<Response> {
	const { method, json, file, noTimeout, stayOn401 } = options;
	const timeout = noTimeout ? undefined : AbortSignal.timeout(TIMEOUT_MS);
	const signal =
		timeout && options.signal
			? AbortSignal.any([timeout, options.signal])
			: (options.signal ?? timeout);
	const response = await (options.fetch ?? fetch)(path, {
		method,
		headers: json === undefined ? undefined : { 'Content-Type': 'application/json' },
		body: json === undefined ? file : JSON.stringify(json),
		signal
	}).catch(() => {
		throw new ApiError(UNREACHABLE);
	});
	if (!response.ok) throw await toError(response, stayOn401);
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
export function apiResponse(path: string, signal?: AbortSignal): Promise<Response> {
	return request(path, { noTimeout: true, signal });
}

/** Sends a large file. `onprogress` gets 0 to 100. */
export function upload(
	path: string,
	file: File,
	onprogress: (percent: number) => void,
	signal: AbortSignal
): Promise<void> {
	const xhr = new XMLHttpRequest();
	return new Promise((resolve, reject) => {
		xhr.open('PUT', path);
		xhr.upload.onprogress = (e) => {
			if (e.lengthComputable) onprogress(Math.floor((e.loaded / e.total) * 100));
		};
		signal.onabort = () => xhr.abort();
		xhr.onabort = () => reject(new ApiError('The upload was stopped'));
		xhr.onerror = () => reject(new ApiError(UNREACHABLE));
		xhr.onload = async () => {
			const response = new Response(xhr.responseText, { status: xhr.status });
			if (response.ok) resolve();
			else reject(await toError(response));
		};
		xhr.send(file);
	});
}

export function errorMessage(error: unknown): string {
	return error instanceof Error ? error.message : String(error);
}
