export function formatMb(mb: number): string {
	return mb >= 1024 ? `${(mb / 1024).toFixed(1)} GB` : `${mb.toFixed(mb < 10 ? 1 : 0)} MB`;
}

/** Seconds as 12.5 s, 3 min, 2 h 10 min or 3 days 4 h. */
export function formatDuration(seconds: number): string {
	if (seconds < 60) return `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} s`;
	const minutes = Math.round(seconds / 60);
	if (minutes < 60) return `${minutes} min`;
	const hours = Math.floor(minutes / 60);
	if (hours < 48) return `${hours} h ${minutes % 60} min`;
	return `${Math.floor(hours / 24)} days ${hours % 24} h`;
}

/** Hours and minutes, with the date if it was not today. */
export function formatSince(time: number, now = new Date()): string {
	const date = new Date(time);
	const today = date.toDateString() === now.toDateString();
	return date.toLocaleString([], {
		...(!today && { day: 'numeric', month: 'short' }),
		hour: '2-digit',
		minute: '2-digit',
		hourCycle: 'h23'
	});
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
