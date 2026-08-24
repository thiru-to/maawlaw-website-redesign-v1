import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { glob, file } from 'astro/loaders';


const articles = defineCollection({
	loader: glob({ pattern: '**/*.md', base: './src/content/articles' }),
	schema: z.object({
		title: z.string(),
		date: z.coerce.date(),
		category: z.enum([
			'Commentaries',
			'Conference Video Clips',
			'Media Interviews',
			'Media Recognition',
			'Publications',
			'Speeches and Conference Panels',
			'News',
		]),
		tags: z.array(z.string()).default([]),
		excerpt: z.string(),
		sourceUrl: z.string().url().optional(),
		sourceName: z.string().optional(),
		video: z
			.object({
				provider: z.enum(['brightcove', 'bnn-bloomberg', 'other']),
				embedUrl: z.string().url(),
			})
			.optional(),
	}),
});

// A single accordion "section" shape shared by the People and Services
// pages, so both can render through one Accordion component.
const accordionSection = z.object({
	id: z.string(),
	title: z.string(),
	kind: z.enum(['list', 'grouped-list', 'timeline', 'text']),
	paragraphs: z.array(z.string()).optional(), // kind: text
	items: z.array(z.string()).optional(), // kind: list
	groups: z
		.array(z.object({ label: z.string(), items: z.array(z.string()) }))
		.optional(), // kind: grouped-list
	entries: z
		.array(
			z.object({
				org: z.string(),
				dates: z.string().optional(),
				description: z.string().optional(),
				url: z.string().url().optional(),
			}),
		)
		.optional(), // kind: timeline
});

const people = defineCollection({
	loader: file('src/content/people/people.json'),
	schema: z.object({
		id: z.string(),
		name: z.string(),
		title: z.string().optional(),
		photo: z.string(),
		bioParagraphs: z.array(z.string()),
		admissions: z.array(z.string()).optional(),
		education: z.array(z.string()).optional(),
		languages: z.string().optional(),
		sections: z.array(accordionSection),
	}),
});

const services = defineCollection({
	loader: file('src/content/services/services.json'),
	schema: accordionSection,
});

const about = defineCollection({
	loader: glob({ pattern: '*.md', base: './src/content/about' }),
	schema: z.object({
		title: z.string(),
		description: z.string(),
	}),
});

export const collections = { articles, people, services, about };
