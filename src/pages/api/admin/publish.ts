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

function slugify(text: string): string {
	return text
		.toString()
		.toLowerCase()
		.trim()
		.normalize('NFD')
		.replace(/[\u0300-\u036f]/g, '') // remove accents
		.replace(/[^a-z0-9\s-]/g, '') // remove invalid chars
		.replace(/[\s_-]+/g, '-') // collapse whitespace and underscores into single dash
		.replace(/^-+|-+$/g, ''); // remove leading/trailing dashes
}

function escapeYamlString(str: string): string {
	return `"${str.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;
}

export const POST: APIRoute = async ({ request }) => {
	try {
		const data = ((await request.json().catch(() => ({}))) || {}) as Record<string, any>;
		const {
			password,
			title,
			date,
			category,
			tags,
			excerpt,
			sourceName,
			sourceUrl,
			videoProvider,
			videoEmbedUrl,
			content,
			customSlug,
		} = data || {};

		// 1. Authenticate
		let expectedPassword = getEnvVar('ADMIN_PASSWORD');
		if (!expectedPassword) {
			expectedPassword = 'admin';
		}

		if (!password || password !== expectedPassword) {
			return new Response(JSON.stringify({ ok: false, error: 'Unauthorized: Invalid password' }), {
				status: 401,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		// 2. Validate required inputs
		if (!title || !title.trim()) {
			return new Response(JSON.stringify({ ok: false, error: 'Article Title is required' }), {
				status: 400,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		if (!date || !date.trim()) {
			return new Response(JSON.stringify({ ok: false, error: 'Publication Date is required' }), {
				status: 400,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		if (!category || !category.trim()) {
			return new Response(JSON.stringify({ ok: false, error: 'Category is required' }), {
				status: 400,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		if (!excerpt || !excerpt.trim()) {
			return new Response(JSON.stringify({ ok: false, error: 'Excerpt is required' }), {
				status: 400,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		if (!content || !content.trim()) {
			return new Response(JSON.stringify({ ok: false, error: 'Article Content body is required' }), {
				status: 400,
				headers: { 'Content-Type': 'application/json' },
			});
		}

		// 3. Generate slug & filename
		const slug = (customSlug && customSlug.trim() ? slugify(customSlug) : slugify(title)) || 'article';
		const filename = `${slug}.md`;

		// 4. Process tags array
		let processedTags: string[] = [];
		if (Array.isArray(tags)) {
			processedTags = tags.map((t) => String(t).trim()).filter(Boolean);
		} else if (typeof tags === 'string') {
			processedTags = tags
				.split(',')
				.map((t) => t.trim())
				.filter(Boolean);
		}

		// 5. Construct YAML frontmatter
		const frontmatterLines: string[] = [
			'---',
			`title: ${escapeYamlString(title.trim())}`,
			`date: ${date.trim()}`,
			`category: ${escapeYamlString(category.trim())}`,
			`tags: [${processedTags.map((t) => escapeYamlString(t)).join(', ')}]`,
			`excerpt: ${escapeYamlString(excerpt.trim())}`,
		];

		if (sourceName && sourceName.trim()) {
			frontmatterLines.push(`sourceName: ${escapeYamlString(sourceName.trim())}`);
		}
		if (sourceUrl && sourceUrl.trim()) {
			frontmatterLines.push(`sourceUrl: ${escapeYamlString(sourceUrl.trim())}`);
		}
		if (videoEmbedUrl && videoEmbedUrl.trim()) {
			frontmatterLines.push('video:');
			frontmatterLines.push(`  provider: ${videoProvider && videoProvider.trim() ? videoProvider.trim() : 'other'}`);
			frontmatterLines.push(`  embedUrl: ${escapeYamlString(videoEmbedUrl.trim())}`);
		}

		frontmatterLines.push('---');
		frontmatterLines.push('');
		frontmatterLines.push(content.trim());
		frontmatterLines.push('');

		const fileContent = frontmatterLines.join('\n');

		// 6. Check GitHub credentials
		const githubToken = getEnvVar('GITHUB_TOKEN');
		const githubRepo = getEnvVar('GITHUB_REPO') || 'thiru-to/maawlaw-website-redesign-v1';
		const githubBranch = getEnvVar('GITHUB_BRANCH') || 'full-redesign';

		let publishedMethod = '';
		let githubError = '';

		// If GitHub token is present, commit directly to GitHub repository
		if (githubToken && githubRepo) {
			try {
				const filePath = `src/content/articles/${filename}`;
				const apiUrl = `https://api.github.com/repos/${githubRepo}/contents/${filePath}${
					githubBranch ? `?ref=${githubBranch}` : ''
				}`;

				// Check if file already exists on this branch to get sha for updating
				let existingSha: string | undefined = undefined;
				const getRes = await fetch(apiUrl, {
					headers: {
						Authorization: `Bearer ${githubToken}`,
						Accept: 'application/vnd.github+json',
						'User-Agent': 'MAAWLAW-CMS',
					},
				});

				if (getRes.ok) {
					const existingData = (await getRes.json()) as any;
					existingSha = existingData?.sha;
				}

				// Encode content to Base64 in UTF-8 safe manner
				const bytes = new TextEncoder().encode(fileContent);
				let binary = '';
				for (let i = 0; i < bytes.length; i++) {
					binary += String.fromCharCode(bytes[i]);
				}
				const base64Content = btoa(binary);

				const putRes = await fetch(`https://api.github.com/repos/${githubRepo}/contents/${filePath}`, {
					method: 'PUT',
					headers: {
						Authorization: `Bearer ${githubToken}`,
						Accept: 'application/vnd.github+json',
						'Content-Type': 'application/json',
						'User-Agent': 'MAAWLAW-CMS',
					},
					body: JSON.stringify({
						message: `feat(article): add ${title.trim()}`,
						content: base64Content,
						sha: existingSha,
						branch: githubBranch,
					}),
				});

				if (putRes.ok) {
					publishedMethod = 'github';
				} else {
					const errorData = await putRes.text();
					githubError = `GitHub API Error (${putRes.status}): ${errorData}`;
				}
			} catch (e: any) {
				githubError = `GitHub request failed: ${e.message}`;
			}
		}

		// Always attempt to write to local filesystem if running in Node environment (local dev)
		if (typeof process !== 'undefined' && process.versions?.node) {
			try {
				const { writeFile } = await import('node:fs/promises');
				const { resolve } = await import('node:path');
				const targetPath = resolve(process.cwd(), 'src/content/articles', filename);
				await writeFile(targetPath, fileContent, 'utf-8');
				if (!publishedMethod) {
					publishedMethod = 'local';
				}
			} catch (e: any) {
				// Handled via fallback
			}
		}

		if (publishedMethod) {
			return new Response(
				JSON.stringify({
					ok: true,
					slug,
					url: `/${slug}/`,
					method: publishedMethod,
					markdown: fileContent,
					message:
						publishedMethod === 'github'
							? 'Article published to GitHub! (Cloudflare deployment takes ~45s; available immediately on localhost).'
							: 'Article saved locally to src/content/articles.',
				}),
				{
					status: 200,
					headers: { 'Content-Type': 'application/json' },
				}
			);
		}

		// Fallback: If neither GitHub nor local FS was configured, return the generated Markdown for download
		return new Response(
			JSON.stringify({
				ok: true,
				slug,
				url: `/${slug}/`,
				method: 'download',
				markdown: fileContent,
				warning: githubError || 'GITHUB_TOKEN not configured. Please download the generated markdown file.',
				message: 'Generated article markdown successfully.',
			}),
			{
				status: 200,
				headers: { 'Content-Type': 'application/json' },
			}
		);
	} catch (err: any) {
		console.error('Article creation error:', err);
		return new Response(JSON.stringify({ ok: false, error: err.message || 'Failed to create article' }), {
			status: 500,
			headers: { 'Content-Type': 'application/json' },
		});
	}
};
