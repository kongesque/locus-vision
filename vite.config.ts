import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';

export default defineConfig({
	plugins: [
		tailwindcss(),
		sveltekit({
			adapter: adapter({ fallback: 'index.html' }),
			// One file, because live pictures use most of the 6 connections of a browser.
			output: { bundleStrategy: 'single' }
		})
	],
	server: {
		// Keep the Host header: the server only accepts changes from its own address.
		proxy: { '/api': { target: 'http://127.0.0.1:3000', changeOrigin: false } }
	},
	test: {
		include: ['src/**/*.test.ts']
	}
});
