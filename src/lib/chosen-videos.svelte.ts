/** Videos the user chose, on their way from the list to the create page. */
class ChosenVideos {
	files = $state.raw<File[]>([]);
}
export const chosen = new ChosenVideos();

/** Many browsers do not know the type of these files. */
const EXTENSIONS = /\.(mp4|mov|mkv|avi|webm|m4v|mpe?g|ts|wmv|flv|3gp)$/i;

export function isVideo(file: File): boolean {
	return file.type.startsWith('video/') || EXTENSIONS.test(file.name);
}
