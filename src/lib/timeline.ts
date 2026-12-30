/** What was found in a video, from `GET /api/videos/{id}/data`. */
export interface VideoData {
	frames: { timestamp: number; boxes: { label: string }[] }[];
}

export function labelsIn(data: VideoData): string[] {
	const labels = new Set<string>();
	for (const frame of data.frames) {
		for (const box of frame.boxes) labels.add(box.label);
	}
	return [...labels].sort();
}

/**
 * The most objects seen at once in each of `size` equal parts of the video.
 * `label` limits it to one kind of object.
 */
export function objectsOverTime(data: VideoData, size: number, label = ''): number[] {
	const buckets = new Array<number>(size);
	const end = data.frames.at(-1)?.timestamp || 1;
	for (const { timestamp, boxes } of data.frames) {
		const i = Math.min(size - 1, Math.floor((timestamp / end) * size));
		const count = label ? boxes.filter((box) => box.label === label).length : boxes.length;
		buckets[i] = Math.max(buckets[i] ?? 0, count);
	}
	// Parts without a frame are like the part before them.
	for (let i = 0; i < size; i++) buckets[i] ??= buckets[i - 1] ?? 0;
	return buckets;
}
