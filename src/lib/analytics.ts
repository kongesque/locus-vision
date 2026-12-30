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
