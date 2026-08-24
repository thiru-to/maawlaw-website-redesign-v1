#!/usr/bin/env python3
"""
WordPress to Astro Markdown Importer for MAAW LAW
Fetches posts category-by-category via the WordPress REST API with embedded metadata,
converts HTML content to clean Markdown, extracts frontmatter, and writes to src/content/articles/.
"""

import sys
import os
import json
import re
import html
import ssl
import time
import urllib.request
import urllib.error
import argparse
from typing import Dict, List, Any, Optional, Tuple

CATEGORIES = [
    {"id": 4, "name": "Conference Video Clips", "slug": "conference-video-clips", "phase": "1A"},
    {"id": 6, "name": "Publications", "slug": "publications", "phase": "1B"},
    {"id": 59, "name": "Commentaries", "slug": "commentaries", "phase": "1C"},
    {"id": 13, "name": "News", "slug": "news", "phase": "1D"},
    {"id": 1, "name": "Uncategorized", "slug": "uncategorized", "phase": "1E"},
    {"id": 5, "name": "Speeches and Conference Panels", "slug": "speeches-and-conference-panels", "phase": "2"},
    {"id": 7, "name": "Media Recognition", "slug": "media-recognition", "phase": "3"},
    {"id": 3, "name": "Media Interviews", "slug": "media-interviews", "phase": "4"},
]

ALLOWED_CATEGORIES = {
    'Commentaries',
    'Conference Video Clips',
    'Media Interviews',
    'Media Recognition',
    'Publications',
    'Speeches and Conference Panels',
    'News',
}

CATEGORY_MAP_FALLBACK = {
    'uncategorized': 'Commentaries',
    'news': 'News',
    'commentaries': 'Commentaries',
    'conference-video-clips': 'Conference Video Clips',
    'publications': 'Publications',
    'speeches-and-conference-panels': 'Speeches and Conference Panels',
    'media-recognition': 'Media Recognition',
    'media-interviews': 'Media Interviews',
}

OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src', 'content', 'articles'))

# SSL context for macOS python without cert bundle
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def clean_yaml_string(val: str) -> str:
    """Escapes string safely for YAML double quotes."""
    if not val:
        return '""'
    escaped = val.replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ').strip()
    return f'"{escaped}"'


def extract_video_embed(html_content: str) -> Tuple[Optional[Dict[str, str]], str]:
    """
    Extracts video provider and embedUrl from iframes.
    Returns (video_dict, cleaned_html).
    """
    iframe_match = re.search(r'<iframe[^>]+src=[\'"]([^\'"]+)[\'"][^>]*>.*?</iframe>', html_content, flags=re.DOTALL | re.IGNORECASE)
    if not iframe_match:
        iframe_match = re.search(r'<iframe[^>]+src=[\'"]([^\'"]+)[\'"][^>]*/>', html_content, flags=re.IGNORECASE)

    if not iframe_match:
        return None, html_content

    embed_url = iframe_match.group(1).strip()
    if embed_url.startswith('//'):
        embed_url = 'https:' + embed_url

    provider = 'other'
    if 'players.brightcove.net' in embed_url or 'brightcove' in embed_url:
        provider = 'brightcove'
    elif 'bnnbloomberg.ca' in embed_url or 'bnn' in embed_url:
        provider = 'bnn-bloomberg'
    elif 'youtube.com' in embed_url or 'youtu.be' in embed_url:
        provider = 'other'
    elif 'vimeo.com' in embed_url:
        provider = 'other'

    cleaned_html = html_content[:iframe_match.start()] + html_content[iframe_match.end():]
    return {"provider": provider, "embedUrl": embed_url}, cleaned_html


from urllib.parse import urlparse

def is_valid_url(url: str) -> bool:
    """Checks if a string is a strictly valid HTTP/HTTPS URL without spaces or invalid chars."""
    if not url:
        return False
    try:
        url = url.strip()
        if ' ' in url or '\n' in url or '\r' in url or '\t' in url:
            return False
        parsed = urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            return False
        if not parsed.netloc or len(parsed.netloc) < 3 or '.' not in parsed.netloc:
            return False
        return True
    except Exception:
        return False


def extract_source_info(html_content: str, post_title: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Finds prominent media source URL and source name in the first paragraph or links.
    """
    links = re.findall(r'<a\s+[^>]*href=[\'"]([^\'"]+)[\'"][^>]*>(.*?)</a>', html_content, flags=re.DOTALL | re.IGNORECASE)
    
    source_url = None
    source_name = None
    
    for href, anchor_text in links:
        href = href.strip()
        if not is_valid_url(href):
            continue
        if 'maawlaw.com' in href or 'mailto:' in href or href.endswith('.pdf'):
            continue
        clean_text = re.sub(r'<[^>]+>', '', anchor_text).strip()
        clean_text = html.unescape(clean_text)
        
        if clean_text and len(clean_text) < 60:
            source_url = href
            source_name = clean_text
            break
        elif not source_url:
            source_url = href

    generic_names = {'article', 'here', 'video', 'link', 'audio', 'listen', 'watch', 'read', 'clip', 'report'}
    if (source_name and source_name.lower() in generic_names) or not source_name:
        for pattern in [
            r'(?:featured in|featured on|interviewed on|interviewed by|on the|on|in)\s+([A-Z][A-Za-z0-9\s&–\-\'\.]+?)(?:\s+(?:talking|discussing|about|column|interview|discusses|explaining|outlining)|$)',
            r'Publishes\s+([A-Za-z0-9\s&–\-\'\.]+?)\s+Column',
        ]:
            m = re.search(pattern, post_title, re.IGNORECASE)
            if m:
                extracted = m.group(1).strip()
                extracted = re.sub(r'\s+(talking|discussing|about|column|interview|discusses|explaining|outlining).*$', '', extracted, flags=re.IGNORECASE).strip()
                if len(extracted) > 1 and len(extracted) < 40:
                    source_name = extracted
                    break

    return source_url, source_name


def html_to_markdown(html_text: str) -> str:
    """Converts HTML to clean, formatted Markdown."""
    if not html_text:
        return ''

    t = html_text
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    t = t.replace('\u00a0', ' ')

    # Headings
    for h in range(6, 0, -1):
        t = re.sub(rf'<h{h}[^>]*>(.*?)</h{h}>', lambda m: f"\n\n{'#' * h} {m.group(1).strip()}\n\n", t, flags=re.DOTALL | re.IGNORECASE)

    # Blockquotes
    t = re.sub(r'<blockquote[^>]*>(.*?)</blockquote>', lambda m: '\n\n' + '\n'.join(f"> {line}" for line in m.group(1).strip().split('\n')) + '\n\n', t, flags=re.DOTALL | re.IGNORECASE)

    # Lists
    def format_li(m):
        return f"\n- {m.group(1).strip()}"
    t = re.sub(r'<li[^>]*>(.*?)</li>', format_li, t, flags=re.DOTALL | re.IGNORECASE)
    t = re.sub(r'</?(?:ul|ol)[^>]*>', '\n', t, flags=re.IGNORECASE)

    # Paragraphs & Divs
    t = re.sub(r'</p>\s*<p[^>]*>', '\n\n', t, flags=re.IGNORECASE)
    t = re.sub(r'<p[^>]*>', '', t, flags=re.IGNORECASE)
    t = re.sub(r'</p>', '\n\n', t, flags=re.IGNORECASE)
    t = re.sub(r'<div[^>]*>', '', t, flags=re.IGNORECASE)
    t = re.sub(r'</div>', '\n\n', t, flags=re.IGNORECASE)

    # Strong / Bold / Italic / Underline
    t = re.sub(r'<(?:strong|b)>(.*?)</(?:strong|b)>', r'**\1**', t, flags=re.DOTALL | re.IGNORECASE)
    t = re.sub(r'<(?:em|i)>(.*?)</(?:em|i)>', r'*\1*', t, flags=re.DOTALL | re.IGNORECASE)
    t = re.sub(r'<u>(.*?)</u>', r'\1', t, flags=re.DOTALL | re.IGNORECASE)

    # Links
    def replace_a(m):
        attrs = m.group(1)
        body = m.group(2).strip()
        href_m = re.search(r'href=[\'"]([^\'"]+)[\'"]', attrs)
        if href_m and body:
            href = href_m.group(1).strip()
            body_clean = re.sub(r'<[^>]+>', '', body).strip()
            if body_clean:
                if is_valid_url(href) or href.startswith('/') or href.startswith('#') or href.startswith('mailto:'):
                    return f"[{body_clean}]({href})"
                else:
                    return body_clean
        return body
    t = re.sub(r'<a\s+([^>]+)>(.*?)</a>', replace_a, t, flags=re.DOTALL | re.IGNORECASE)

    # Images
    def replace_img(m):
        attrs = m.group(1)
        src_m = re.search(r'src=[\'"]([^\'"]+)[\'"]', attrs)
        alt_m = re.search(r'alt=[\'"]([^\'"]*)[\'"]', attrs)
        src = src_m.group(1).strip() if src_m else ''
        alt = alt_m.group(1).strip() if alt_m else ''
        if src:
            return f"\n\n![{alt}]({src})\n\n"
        return ''
    t = re.sub(r'<img\s+([^>]+)/?>', replace_img, t, flags=re.IGNORECASE)
    t = re.sub(r'</?figure[^>]*>', '\n\n', t, flags=re.IGNORECASE)

    # Clean leftover linebreaks and tags
    t = re.sub(r'<br\s*/?>', '\n', t, flags=re.IGNORECASE)
    t = re.sub(r'<[^>]+>', '', t)

    # Unescape HTML entities
    t = html.unescape(t)

    # Clean multiple blank lines
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def clean_excerpt(raw_excerpt: str, content_markdown: str) -> str:
    """Generates a clean plaintext excerpt."""
    clean = re.sub(r'<[^>]+>', '', raw_excerpt or '')
    clean = html.unescape(clean)
    clean = clean.replace('\u00a0', ' ')
    clean = re.sub(r'\[&hellip;\]|\[\.\.\.\]|…', '', clean).strip()
    clean = re.sub(r'\s+', ' ', clean).strip()

    if not clean or len(clean) < 20:
        first_para = content_markdown.split('\n\n')[0] if content_markdown else ''
        first_para = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', first_para)
        first_para = re.sub(r'[*_#>`]', '', first_para)
        clean = first_para[:250].strip()

    if len(clean) > 300:
        clean = clean[:297].rsplit(' ', 1)[0] + '…'

    return clean


def resolve_category(post_categories: List[str], default_cat_name: str) -> str:
    """Maps WordPress categories to valid Astro schema category enum."""
    valid = [c for c in post_categories if c in ALLOWED_CATEGORIES]
    if valid:
        return valid[0]

    for c in post_categories:
        slug = c.lower().replace(' ', '-')
        if slug in CATEGORY_MAP_FALLBACK:
            return CATEGORY_MAP_FALLBACK[slug]

    if default_cat_name in ALLOWED_CATEGORIES:
        return default_cat_name
    return 'Commentaries'


def fetch_json(url: str, max_retries: int = 5, backoff_factor: float = 2.0) -> Tuple[Any, Dict[str, str]]:
    """Fetches JSON with automatic retry on network errors or rate limits."""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko)',
        'Accept': 'application/json',
    }
    req = urllib.request.Request(url, headers=headers)
    
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            with urllib.request.urlopen(req, context=SSL_CTX, timeout=30) as resp:
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                data = json.loads(resp.read().decode('utf-8'))
                return data, resp_headers
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionResetError) as e:
            last_error = e
            if attempt < max_retries:
                sleep_time = backoff_factor ** attempt
                print(f"    [Retry {attempt}/{max_retries}] Error: {e}. Retrying in {sleep_time:.1f}s...")
                time.sleep(sleep_time)
            else:
                raise last_error


def process_post(post: Dict[str, Any], default_cat_name: str, overwrite: bool = True) -> Tuple[str, str]:
    """
    Processes a single WordPress post JSON object into a Markdown file.
    Returns (status, filename).
    """
    raw_slug = post.get('slug') or f"post-{post.get('id')}"
    slug = urllib.parse.unquote(raw_slug).replace('•', '').replace('\u200e', '').replace('\u200f', '').strip('-')
    slug = re.sub(r'-+', '-', slug)
    filename = f"{slug}.md"
    filepath = os.path.join(OUTPUT_DIR, filename)

    # Extract date
    raw_date = post.get('date', '2026-01-01')
    date_str = raw_date.split('T')[0] if 'T' in raw_date else raw_date

    # Extract title
    raw_title = post.get('title', {}).get('rendered', 'Untitled')
    title = html.unescape(raw_title).strip()
    title = re.sub(r'\s+', ' ', title)

    # Extract raw content
    raw_content = post.get('content', {}).get('rendered', '')

    # Extract video
    video_info, content_no_video = extract_video_embed(raw_content)

    # Extract sourceUrl and sourceName
    source_url, source_name = extract_source_info(raw_content, title)

    # Convert HTML to Markdown
    markdown_body = html_to_markdown(content_no_video)

    # Extract excerpt
    raw_excerpt = post.get('excerpt', {}).get('rendered', '')
    excerpt = clean_excerpt(raw_excerpt, markdown_body)

    # Extract embedded categories & tags
    embedded_terms = post.get('_embedded', {}).get('wp:term', [])
    cat_terms = embedded_terms[0] if len(embedded_terms) > 0 else []
    tag_terms = embedded_terms[1] if len(embedded_terms) > 1 else []

    post_cat_names = [html.unescape(t.get('name', '')) for t in cat_terms if t.get('name')]
    category = resolve_category(post_cat_names, default_cat_name)

    tags = []
    for t in tag_terms:
        tag_name = html.unescape(t.get('name', '')).strip()
        if tag_name and tag_name not in tags:
            tags.append(tag_name)

    # If existing file exists and overwrite is False, skip
    if os.path.exists(filepath) and not overwrite:
        return 'skipped', filename

    # Build YAML frontmatter
    lines = ['---']
    lines.append(f"title: {clean_yaml_string(title)}")
    lines.append(f"date: {date_str}")
    lines.append(f"category: {clean_yaml_string(category)}")
    
    tags_formatted = ', '.join(clean_yaml_string(t) for t in tags)
    lines.append(f"tags: [{tags_formatted}]")
    lines.append(f"excerpt: {clean_yaml_string(excerpt)}")

    if source_url:
        if source_url.startswith('http://') or source_url.startswith('https://'):
            lines.append(f"sourceUrl: {clean_yaml_string(source_url)}")
            if source_name:
                lines.append(f"sourceName: {clean_yaml_string(source_name)}")

    if video_info:
        lines.append("video:")
        lines.append(f"  provider: {video_info['provider']}")
        lines.append(f"  embedUrl: {clean_yaml_string(video_info['embedUrl'])}")

    lines.append('---')
    lines.append('')
    lines.append(markdown_body)
    lines.append('')

    file_content = '\n'.join(lines)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(file_content)

    return 'created', filename


def import_category(cat_info: Dict[str, Any], limit: Optional[int] = None, overwrite: bool = True) -> int:
    """Imports all posts for a given category."""
    cat_id = cat_info['id']
    cat_name = cat_info['name']
    cat_slug = cat_info['slug']

    print(f"\n=======================================================")
    print(f"📥 Category: [{cat_name}] (ID: {cat_id}, Slug: {cat_slug})")
    print(f"=======================================================")

    page = 1
    per_page = 20
    total_imported = 0
    total_pages = 1

    while True:
        url = f"https://www.maawlaw.com/wp-json/wp/v2/posts?categories={cat_id}&per_page={per_page}&page={page}&_embed=1"
        try:
            posts, headers = fetch_json(url)
            total_posts_header = headers.get('x-wp-total', '?')
            total_pages_header = int(headers.get('x-wp-totalpages', 1))
            total_pages = total_pages_header
        except urllib.error.HTTPError as e:
            if e.code == 400:
                break
            print(f"  ❌ Error fetching page {page}: {e}")
            break
        except Exception as e:
            print(f"  ❌ Unexpected error fetching page {page}: {e}")
            break

        if not posts or not isinstance(posts, list):
            break

        print(f"  Page {page}/{total_pages} (Fetched {len(posts)} posts, Total category count: {total_posts_header})")

        for p in posts:
            status, fname = process_post(p, default_cat_name=cat_name, overwrite=overwrite)
            total_imported += 1
            if total_imported % 10 == 0 or len(posts) < 10:
                print(f"    [{total_imported}] {status}: {fname}")

            if limit and total_imported >= limit:
                print(f"  Reached limit of {limit} posts.")
                return total_imported

        if page >= total_pages:
            break

        page += 1
        time.sleep(0.5)

    print(f"  ✅ Completed [{cat_name}]: {total_imported} posts imported.")
    return total_imported


def main():
    parser = argparse.ArgumentParser(description="Import WordPress posts to Astro Markdown")
    parser.add_argument('--category', '-c', type=str, help="Specific category name, slug, or ID to import")
    parser.add_argument('--phase', '-p', type=str, help="Specific phase (e.g. 1, 1A, 2, 3, 4)")
    parser.add_argument('--all', '-a', action='store_true', help="Import all categories")
    parser.add_argument('--limit', '-l', type=int, help="Limit number of posts per category")
    parser.add_argument('--no-overwrite', action='store_true', help="Do not overwrite existing markdown files")

    args = parser.parse_args()

    overwrite = not args.no_overwrite

    if args.category:
        target = args.category.strip().lower()
        matched = [c for c in CATEGORIES if str(c['id']) == target or c['slug'].lower() == target or c['name'].lower() == target]
        if not matched:
            print(f"❌ Category '{args.category}' not found. Available categories:")
            for c in CATEGORIES:
                print(f"  - {c['name']} (ID: {c['id']}, Slug: {c['slug']})")
            sys.exit(1)
        for cat in matched:
            import_category(cat, limit=args.limit, overwrite=overwrite)

    elif args.phase:
        target_phase = args.phase.strip().upper()
        matched = [c for c in CATEGORIES if c['phase'] == target_phase or c['phase'].startswith(target_phase)]
        if not matched:
            print(f"❌ Phase '{args.phase}' not found.")
            sys.exit(1)
        for cat in matched:
            import_category(cat, limit=args.limit, overwrite=overwrite)

    elif args.all:
        total_all = 0
        for cat in CATEGORIES:
            count = import_category(cat, limit=args.limit, overwrite=overwrite)
            total_all += count
        print(f"\n🎉 Total imported across all categories: {total_all}")

    else:
        parser.print_help()
        print("\nAvailable Categories:")
        for c in CATEGORIES:
            print(f"  Phase {c['phase']}: {c['name']} (ID: {c['id']}, Slug: {c['slug']})")


if __name__ == '__main__':
    main()
