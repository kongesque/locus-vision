/** Visits to a zone, or crossings of a line in one direction, in one hour. */
export interface HourRow {
	/** Start of the hour, in the time zone of the server */
	bucket: string;
	zone_id: string;
	zone: string;
	direction: 'in' | 'out' | null;
	visits: number;
	/** Seconds. Null for lines. */
	avg_dwell_time: number | null;
}

export interface PeakHours {
	hours: { hour: number; count: number; missing: number }[];
	peak_hour: number;
	total_events: number;
	/** The part of the time that the camera did not watch, 0 to 1. Also for each hour. */
	missing: number;
}

/** A day compared with the same weekday in past weeks. Null when there are not enough of them. */
export interface Usual {
	/** False when the camera was off for a part of the day */
	complete: boolean;
	/** How many past days can be compared */
	weeks: number;
	min_weeks: number;
	/** The last hour of the day until now */
	until_hour: number;
	/** Visits until this time of the day */
	usual: number | null;
	unusual: 'more' | 'fewer' | null;
	hours: number[] | null;
}

/** How often objects were seen in each cell of the picture. */
export interface HeatmapGrid {
	columns: number;
	rows: number;
	/** x and y are cell numbers. */
	points: { x: number; y: number; count: number }[];
}

export interface Report {
	rows: HourRow[];
	peak: PeakHours;
	heatmap: HeatmapGrid;
	/** For a single day */
	usual?: Usual;
}

/** One sentence about how normal a day is. `weekday` is for example "Friday". */
export function usualText(usual: Usual, weekday: string, isToday: boolean): string {
	const { complete, weeks, min_weeks, unusual } = usual;
	if (!complete) {
		return `Not compared with other ${weekday}s, because the camera was off for a part of the day.`;
	}
	if (usual.usual === null) {
		return `Can be compared after ${min_weeks} ${weekday}s. So far: ${weeks}.`;
	}
	const count = `about ${usual.usual.toLocaleString()}${isToday ? ' by now' : ''}`;
	if (!unusual) return `A ${weekday} usually has ${count}.`;
	return `${unusual === 'more' ? 'More' : 'Fewer'} than usual for a ${weekday}, which has ${count}.`;
}

/** The average time in a zone over all visits, in seconds. */
export function averageDwell(rows: HourRow[]): number {
	let visits = 0;
	let seconds = 0;
	for (const row of rows) {
		if (row.avg_dwell_time === null) continue;
		visits += row.visits;
		seconds += row.visits * row.avg_dwell_time;
	}
	return visits ? seconds / visits : 0;
}

export function formatHour(hour: number): string {
	return new Date(2000, 0, 1, hour).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}
