export type Theme = 'dark' | 'light' | 'system';

/** src/app.html reads this key too, before the page is painted. */
const KEY = 'theme';

export function getTheme(): Theme {
	const saved = localStorage.getItem(KEY);
	return saved === 'light' || saved === 'system' ? saved : 'dark';
}

export function setTheme(theme: Theme): void {
	localStorage.setItem(KEY, theme);
	applyTheme();
}

export function applyTheme(): void {
	const theme = getTheme();
	const light =
		theme === 'system' ? matchMedia('(prefers-color-scheme: light)').matches : theme === 'light';
	const root = document.documentElement;
	root.classList.toggle('light', light);
	document
		.querySelector('meta[name="theme-color"]')
		?.setAttribute('content', getComputedStyle(root).getPropertyValue('--background'));
}
