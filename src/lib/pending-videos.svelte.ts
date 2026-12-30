import { newId } from './id';

export interface PendingVideo {
	id: string;
	file: File;
}

/** Videos the user chose, on their way from the list to the create page. */
export const pending = $state<{ videos: PendingVideo[] }>({ videos: [] });

/** Many browsers do not know the type of these files. */
const EXTENSIONS = /\.(mp4|mov|mkv|avi|webm|m4v|mpe?g|ts|wmv|flv|3gp)$/i;

export function isVideo(file: File): boolean {
	return file.type.startsWith('video/') || EXTENSIONS.test(file.name);
}

export function setPendingVideos(files: File[]): void {
	pending.videos = files.map((file) => ({ id: newId(), file }));
}
