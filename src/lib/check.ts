import type { Check } from './types.ts';

/** With fewer objects, the real error can be much larger than what was found. */
export const ENOUGH = 50;

/** The chance of `wrong` or fewer errors in `count` objects */
function chanceUpTo(wrong: number, count: number, error: number): number {
	let term = (1 - error) ** count;
	let sum = term;
	for (let i = 1; i <= wrong; i++) {
		term *= ((count - i + 1) / i) * (error / (1 - error));
		sum += term;
	}
	return sum;
}

/** The value where `isBelow` changes, between 0 and 1 */
function limit(isBelow: (value: number) => boolean): number {
	let [low, high] = [0, 1];
	for (let i = 0; i < 30; i++) {
		const middle = (low + high) / 2;
		if (isBelow(middle)) low = middle;
		else high = middle;
	}
	return low;
}

/** Between which shares of errors the real one is, with 95% certainty (Clopper-Pearson) */
export function errorRange(wrong: number, count: number): [number, number] {
	return [
		wrong === 0 ? 0 : limit((error) => 1 - chanceUpTo(wrong - 1, count, error) < 0.025),
		wrong >= count ? 1 : limit((error) => chanceUpTo(wrong, count, error) > 0.025)
	];
}

const percent = (share: number) => `${Math.round(share * 100)}%`;

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);

export interface CheckResult {
	byHand: number;
	byLocus: number;
	/** For example "8% too few" */
	text: string;
	/** How far off the real error can be */
	range: string;
}

/** The checks of one zone or line. In and out are compared apart, or errors could hide each other. */
export function checkResult(checks: Check[]): CheckResult {
	const differences = checks.map((check) => check.by_locus - check.by_hand);
	const byHand = sum(checks.map((check) => check.by_hand));
	const wrong = sum(differences.map(Math.abs));
	const way = differences.every((d) => d <= 0)
		? 'too few'
		: differences.every((d) => d >= 0)
			? 'too many'
			: 'wrong';
	const share = wrong / byHand;
	const text =
		wrong === 0 ? 'No difference' : `${share < 0.01 ? 'Less than 1%' : percent(share)} ${way}`;
	const [low, high] = errorRange(wrong, byHand);
	const range =
		wrong >= byHand
			? ''
			: wrong === 0
				? `up to ${percent(high)}`
				: `${percent(low)} to ${percent(high)}`;
	return { byHand, byLocus: sum(checks.map((check) => check.by_locus)), text, range };
}

/** Add a round to the rounds before it. */
export function addRound(before: Check[], round: Check[]): Check[] {
	return round.map((check) => {
		const old = before.find(({ count }) => count === check.count);
		if (!old) return check;
		return {
			count: check.count,
			by_hand: old.by_hand + check.by_hand,
			by_locus: old.by_locus + check.by_locus
		};
	});
}
