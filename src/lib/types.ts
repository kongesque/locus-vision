export interface User {
	id: number;
	email: string;
	name: string;
	role: 'admin' | 'viewer';
}

export interface Account extends User {
	is_active: boolean;
}

/** A position in the picture, 0 to 1 from the top left corner. */
export interface Point {
	x: number;
	y: number;
}

/** Lines count crossings from side A to side B ("in") or back ("out"). */
export type Direction = 'both' | 'in' | 'out';

export interface Zone {
	id: string;
	name: string;
	type: 'polygon' | 'line';
	points: Point[];
	color: string;
	/** Names of the objects to count. Empty: all. */
	classes: string[];
	direction: Direction;
}

export interface Camera {
	id: string;
	name: string;
	url: string | null;
	device_id: string | null;
	model_name: string;
	fps: number;
	confidence_threshold: number;
	/** "draft" until it has been set up. */
	status: string;
	zones: Zone[];
	/** Names of the objects to count when there are no zones. Empty: all. */
	classes: string[];
}

/** An object in a live picture. Positions are 0 to 1. */
export interface Box {
	id: number;
	label: string;
	x: number;
	y: number;
	w: number;
	h: number;
	/** "inside" a zone or on a line now, "counted" before, or only "seen" */
	state: 'seen' | 'counted' | 'inside';
	/** Time in the zone */
	seconds: number;
}

export interface VideoTask {
	id: string;
	filename: string;
	name: string | null;
	status: 'uploading' | 'pending' | 'processing' | 'completed' | 'failed';
	progress: number;
	created_at: string;
	duration: string | null;
	model_name: string | null;
	fps: number | null;
	total_count: number | null;
	/** By zone ID */
	zone_counts: Record<string, number>;
	zones: Zone[];
	error_message: string | null;
}

export interface Model {
	name: string;
	label: string;
	size_mb: number;
	installed: boolean;
	custom: boolean;
}

export interface ModelList {
	models: Model[];
	default_model: string;
}

export interface AppSettings {
	allow_signup: boolean;
	default_model: string;
}

export interface SystemStats {
	system: {
		cpu_percent: number;
		memory_percent: number;
		memory_used_mb: number;
		memory_total_mb: number;
		processes: { pid: number; name: string; cpu_percent: number; memory_mb: number }[];
	};
	storage: {
		total: { used_gb: number; free_gb: number; total_gb: number; percent: number };
		videos: { size_gb: number; file_count: number };
		database: { size_mb: number };
	};
	detector: {
		model_name: string | null;
		inference_ms: { p50: number; p90: number; p99: number };
		inferences: number;
		avg_detections: number;
	};
	/** Only the cameras that are running. */
	cameras: { id: string; name: string; fps: number; total_frames: number }[];
}
