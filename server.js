// Runs the built web app on one address and forwards /api to the API server.
import http from 'node:http';

const { PORT = '3000', HOST = '0.0.0.0', LOCUS_API_URL = 'http://127.0.0.1:8000' } = process.env;
const api = new URL(LOCUS_API_URL);

// Without ORIGIN, SvelteKit expects https and rejects forms on plain HTTP.
if (!process.env.ORIGIN) process.env.PROTOCOL_HEADER ??= 'x-forwarded-proto';
const { handler } = await import('./build/handler.js');

function forward(req, res) {
	const headers = {
		...req.headers,
		connection: 'close',
		'x-forwarded-for': req.socket.remoteAddress
	};
	const upstream = http.request(
		{ hostname: api.hostname, port: api.port || 80, method: req.method, path: req.url, headers },
		(answer) => {
			delete answer.headers.connection;
			res.writeHead(answer.statusCode, answer.headers);
			answer.on('error', () => res.destroy());
			answer.pipe(res);
		}
	);
	upstream.on('error', () => {
		if (res.headersSent) return res.destroy();
		res.writeHead(502, { 'content-type': 'application/json' });
		res.end('{"detail":"The API server is not reachable"}');
	});
	res.on('close', () => upstream.destroy()); // ends live streams when a viewer leaves
	req.pipe(upstream);
}

const server = http.createServer((req, res) => {
	if (req.url.startsWith('/api/')) return forward(req, res);
	req.headers['x-forwarded-proto'] ??= 'http';
	handler(req, res);
});
server.requestTimeout = 0; // large videos can take longer than the default 5 minutes
server.listen(Number(PORT), HOST, () => console.log(`Locus Vision: http://localhost:${PORT}`));
