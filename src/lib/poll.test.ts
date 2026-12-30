import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { poll } from './poll.ts';

let page: EventTarget & { hidden: boolean };

function setHidden(hidden: boolean) {
	page.hidden = hidden;
	page.dispatchEvent(new Event('visibilitychange'));
}

beforeEach(() => {
	vi.useFakeTimers();
	page = Object.assign(new EventTarget(), { hidden: false });
	vi.stubGlobal('document', page);
});

afterEach(() => {
	vi.useRealTimers();
	vi.unstubAllGlobals();
});

it('runs now, then after each interval, until it is stopped', async () => {
	const task = vi.fn(async () => {});
	const stop = poll(task, 1000);
	expect(task).toHaveBeenCalledTimes(1);
	await vi.advanceTimersByTimeAsync(2000);
	expect(task).toHaveBeenCalledTimes(3);
	stop();
	await vi.advanceTimersByTimeAsync(5000);
	expect(task).toHaveBeenCalledTimes(3);
});

it('waits for a slow task', async () => {
	const task = vi.fn(() => new Promise<void>((resolve) => setTimeout(resolve, 5000)));
	const stop = poll(task, 1000);
	await vi.advanceTimersByTimeAsync(4900);
	setHidden(false);
	expect(task).toHaveBeenCalledTimes(1);
	await vi.advanceTimersByTimeAsync(1200);
	expect(task).toHaveBeenCalledTimes(2);
	stop();
});

it('pauses while the page is hidden', async () => {
	const task = vi.fn(async () => {});
	const stop = poll(task, 1000);
	await vi.advanceTimersByTimeAsync(0);
	setHidden(true);
	await vi.advanceTimersByTimeAsync(5000);
	expect(task).toHaveBeenCalledTimes(1);
	setHidden(false);
	expect(task).toHaveBeenCalledTimes(2);
	stop();
});

it('ends when the task returns false, but not when it fails', async () => {
	const task = vi
		.fn<() => Promise<boolean>>()
		.mockRejectedValueOnce(new Error())
		.mockResolvedValue(false);
	poll(task, 1000);
	await vi.advanceTimersByTimeAsync(5000);
	expect(task).toHaveBeenCalledTimes(2);
});
