import { defineMiddleware } from 'astro:middleware';

export const onRequest = defineMiddleware((context, next) => {
	const { pathname } = context.url;

	if (
		pathname === '/' ||
		pathname.endsWith('/') ||
		pathname.includes('.') ||
		pathname.startsWith('/api/')
	) {
		return next();
	}

	const url = new URL(context.url);
	url.pathname = `${pathname}/`;
	return context.redirect(`${url.pathname}${url.search}`, 301);
});
