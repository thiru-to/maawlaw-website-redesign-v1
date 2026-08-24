import type { APIRoute } from 'astro';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
	const wantsJson = request.headers.get('accept')?.includes('application/json') ?? false;
	return jsonResponse(wantsJson, 200, 'Mail not enabled in Demo');
};

function jsonResponse(wantsJson: boolean, status: number, error?: string) {
	if (wantsJson) {
		return new Response(JSON.stringify({ ok: status < 400, error }), {
			status,
			headers: { 'Content-Type': 'application/json' },
		});
	}
	return new Response(error ?? 'OK', { status });
}
