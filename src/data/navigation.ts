export const navItems = [
	{ href: '/', label: 'Home' },
	{ href: '/about/', label: 'About' },
	{ href: '/people/', label: 'People' },
	{ href: '/services/', label: 'Services' },
	{ href: '/news/', label: 'News' },
	{ href: '/contact/', label: 'Contact' },
] as const;

export function isActivePath(currentPath: string, href: string): boolean {
	const path = currentPath.replace(/\/+$/, '') || '/';
	const target = href.replace(/\/+$/, '') || '/';
	return target === '/' ? path === '/' : path === target || path.startsWith(`${target}/`);
}
