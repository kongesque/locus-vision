/** Lets the browser save a text as a file. */
export function downloadText(text: string, filename: string): void {
	const type = filename.endsWith('.json') ? 'application/json' : 'text/csv';
	const url = URL.createObjectURL(new Blob([text], { type }));
	const link = document.createElement('a');
	link.href = url;
	link.download = filename;
	link.click();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}
