import type { APIRoute } from 'astro';
import { env } from 'cloudflare:workers';

export const prerender = false;

function getEnvVar(key: string): string | undefined {
	try {
		if (typeof env !== 'undefined' && (env as any)[key]) return (env as any)[key];
	} catch (_) {}
	if (typeof process !== 'undefined' && process.env && process.env[key]) return process.env[key];
	if (typeof import.meta !== 'undefined' && (import.meta as any).env && (import.meta as any).env[key]) return (import.meta as any).env[key];
	return undefined;
}

export const POST: APIRoute = async ({ request }) => {
	try {
		const data = ((await request.json().catch(() => ({}))) || {}) as Record<string, any>;
		const password = typeof data?.password === 'string' ? data.password.trim() : '';

		// Resolve configured admin password
		let expectedPassword = getEnvVar('ADMIN_PASSWORD') || 'admin';

		if (!password) {
			return new Response(JSON.stringify({ ok: false, error: 'Password is required' }), {
				status: 400,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		if (password !== expectedPassword) {
			return new Response(JSON.stringify({ ok: false, error: 'Invalid password' }), {
				status: 401,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		return new Response(JSON.stringify({ ok: true, message: 'Authenticated' }), {
			status: 200,
			headers: { 'Content-Type': 'application/json' },
		});
	} catch (err: any) {
		return new Response(JSON.stringify({ ok: false, error: err.message || 'Verification failed' }), {
			status: 500,
			headers: { 'Content-Type': 'application/json' },
		});
	}
};
