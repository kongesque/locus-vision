export function formatMb(mb: number): string {
	return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${mb.toFixed(mb < 10 ? 1 : 0)} MB`;
}

/** Seconds as 1:05, or 1:02:05 from one hour on. */
export function formatClock(seconds: number): string {
	const s = Math.floor(seconds % 60);
	const m = Math.floor(seconds / 60) % 60;
	const h = Math.floor(seconds / 3600);
	const two = (n: number) => String(n).padStart(2, '0');
	return h ? `${h}:${two(m)}:${two(s)}` : `${m}:${two(s)}`;
}

/** Seconds as 12.5 s, 3 min or 2 h 10 min. */
export function formatDuration(seconds: number): string {
	if (seconds < 60) return `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} s`;
	const minutes = Math.round(seconds / 60);
	if (minutes < 60) return `${minutes} min`;
	return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

/** The time of the last day, the date before that. */
export function formatTime(date: Date, now = Date.now()): string {
	return now - date.getTime() < 86_400_000
		? date.toLocaleTimeString([], { timeStyle: 'medium', hourCycle: 'h23' })
		: date.toLocaleDateString([], { day: 'numeric', month: 'short' });
}

/** SQLite times are UTC, but do not say so. */
export function parseUtc(time: string): Date {
	return new Date(/Z|[+-]\d\d:\d\d$/.test(time) ? time : `${time.replace(' ', 'T')}Z`);
}

export function formatDate(date: Date): string {
	return date.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
}

export function plural(count: number, word: string): string {
	return `${count.toLocaleString()} ${word}${count === 1 ? '' : 's'}`;
}
