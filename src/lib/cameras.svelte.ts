import { api } from './api.ts';
import type { Camera } from './types.ts';

/** The cameras, for the sidebar, the Cameras page and Analytics. */
export const cameras = $state<{ list?: Camera[] }>({});

export async function loadCameras(): Promise<Camera[]> {
	return (cameras.list = await api<Camera[]>('/api/cameras'));
}

/** For the sidebar, where only the names are missing after an error. */
export function refreshCameras(): void {
	loadCameras().catch(() => {});
}
