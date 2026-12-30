export type Theme = 'light' | 'dark' | 'system';

/** src/app.html reads this key too, before the page is painted. */
const KEY = 'mode-watcher-mode';

export function getTheme(): Theme {
	const saved = localStorage.getItem(KEY);
	return saved === 'light' || saved === 'dark' ? saved : 'system';
}

export function setTheme(theme: Theme): void {
	localStorage.setItem(KEY, theme);
	applyTheme();
}

export function applyTheme(): void {
	const theme = getTheme();
	const dark =
		theme === 'system' ? matchMedia('(prefers-color-scheme: dark)').matches : theme === 'dark';
	document.documentElement.classList.toggle('dark', dark);
}
