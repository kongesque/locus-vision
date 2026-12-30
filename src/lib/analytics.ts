import type { Point } from './types';

export interface HourRow {
	/** Start of the hour, in the time zone of the server */
	bucket: string;
	zone_id: string;
	zone: string;
	visits: number;
	/** Seconds */
	avg_dwell_time: number;
}

export interface PeakHours {
	hours: { hour: number; count: number; avg_dwell: number }[];
	peak_hour: number;
	total_events: number;
}

export interface Report {
	rows: HourRow[];
	peak: PeakHours;
	points: Point[];
}

/** The average time in a zone over all visits, in seconds. */
export function averageDwell(rows: HourRow[]): number {
	const visits = rows.reduce((sum, row) => sum + row.visits, 0);
	const seconds = rows.reduce((sum, row) => sum + row.visits * row.avg_dwell_time, 0);
	return visits ? seconds / visits : 0;
}

export function formatHour(hour: number): string {
	return new Date(2000, 0, 1, hour).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}
