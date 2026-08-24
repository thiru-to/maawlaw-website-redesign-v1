import type { APIRoute } from 'astro';
import { env } from 'cloudflare:workers';

export const prerender = false;

const DESTINATION = 'info@maawlaw.com';
const SENDER = 'website@maawlaw.com';

function escapeHtml(value: string) {
	return value
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;');
}

export const POST: APIRoute = async ({ request }) => {
	const wantsJson = request.headers.get('accept')?.includes('application/json') ?? false;

	try {
		const formData = await request.formData();

		// Honeypot — real visitors never fill this hidden field.
		if (formData.get('company')) {
			return jsonResponse(wantsJson, 200);
		}

		const name = String(formData.get('name') ?? '').trim();
		const email = String(formData.get('email') ?? '').trim();
		const subject = String(formData.get('subject') ?? '').trim() || 'New contact form message';
		const message = String(formData.get('message') ?? '').trim();

		if (!name || !email || !message) {
			return jsonResponse(wantsJson, 400, 'Please fill in your name, email, and message.');
		}

		await env.EMAIL.send({
			to: DESTINATION,
			from: SENDER,
			subject: `[MAAW LAW Contact] ${subject}`,
			text: `From: ${name} <${email}>\n\n${message}`,
			html: `<p><strong>From:</strong> ${escapeHtml(name)} &lt;${escapeHtml(email)}&gt;</p><p>${escapeHtml(message).replace(/\n/g, '<br>')}</p>`,
		});

		return jsonResponse(wantsJson, 200);
	} catch (error) {
		console.error('Contact form submission failed', error);
		return jsonResponse(wantsJson, 500, 'Something went wrong. Please try again or email us directly.');
	}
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
