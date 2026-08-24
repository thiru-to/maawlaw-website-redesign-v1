import sharp from 'sharp';
import { mkdir, stat } from 'node:fs/promises';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const destDir = path.join(root, 'src/assets/images/hero');
await mkdir(destDir, { recursive: true });

const jobs = [
	// Keep a native QHD source for full-bleed displays. The JPEG masters in
	// /tmp/maaw-heroes are higher resolution than the earlier 1536px PNGs.
	{ src: '/tmp/maaw-heroes/toronto2.jpg', name: 'toronto.webp', position: 'top' },
	{ src: '/tmp/maaw-heroes/nyc2.jpg', name: 'nyc.webp', position: 'centre' },
	{ src: '/tmp/maaw-heroes/paris.jpg', name: 'paris.webp', position: 'centre' },
	{ src: '/tmp/maaw-heroes/capetown.jpg', name: 'capetown.webp', position: 'centre' },
	{ src: '/tmp/maaw-heroes/rio2.jpg', name: 'rio.webp', position: 'centre' },
	{ src: '/tmp/maaw-heroes/bangkok.jpg', name: 'bangkok.webp', position: 'top' },
	{ src: '/tmp/maaw-heroes/chambers16.jpg', name: 'chambers.webp', position: 'centre' },
];

for (const job of jobs) {
	const dest = path.join(destDir, job.name);
	await sharp(job.src)
		.rotate()
		.resize(2560, 1440, { fit: 'cover', position: job.position })
		.webp({ quality: 82, effort: 6 })
		.toFile(dest);
	const meta = await sharp(dest).metadata();
	const { size } = await stat(dest);
	console.log(`${job.name} ${meta.width}x${meta.height} ${(size / 1024).toFixed(0)}KB`);
}
