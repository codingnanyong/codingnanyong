"""Update each blog independently, retaining its previous posts during outages."""

import html
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


START = '<!-- BLOG-POST-LIST:START -->'
END = '<!-- BLOG-POST-LIST:END -->'
FEEDS = {
    'Velog': ('https://v3.velog.io/rss/@codingnanyong',
              'https://v3.velog.io/rss/codingnanyong'),
    'Medium': ('https://medium.com/feed/@codingnanyong',),
}
LIMIT = 3


def fetch_posts(url):
    request = Request(url, headers={
        'User-Agent': 'codingnanyong-profile/1.0 (+https://github.com/codingnanyong/codingnanyong)',
        'Accept': 'application/rss+xml, application/xml;q=0.9, text/xml;q=0.8',
    })
    with urlopen(request, timeout=20) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError('RSS response exceeds 2 MB')
    root = ET.fromstring(data)
    if root.tag != 'rss':
        raise ValueError('Response is not an RSS feed')
    posts = []
    seen = set()
    for item in root.findall('./channel/item'):
        title = ' '.join((item.findtext('title') or '').split())
        link = (item.findtext('link') or '').strip()
        parsed = urlsplit(link)
        if not title or parsed.scheme not in ('https', 'http') or not parsed.netloc:
            continue
        if link in seen:
            continue
        seen.add(link)
        title = html.escape(title, quote=False)
        title = re.sub(r'([\\`*\[\]_])', r'\\\1', title)
        link = link.replace('(', '%28').replace(')', '%29')
        posts.append(f'- **[{title}]({link})**')
    if not posts:
        raise ValueError('RSS feed contains no valid posts')
    return posts[:LIMIT]


def collect_posts(urls, fetch=fetch_posts, sleep=time.sleep):
    errors = []
    for attempt in range(3):
        for url in urls:
            try:
                return fetch(url), None
            except (HTTPError, URLError, TimeoutError, OSError, ValueError, ET.ParseError) as error:
                errors.append(f'{url}: {error}')
                if isinstance(error, HTTPError):
                    error.close()
        if attempt < 2:
            sleep(5 * (attempt + 1))
    return None, errors[-1]


def previous_posts(block, name):
    # Read both the original mixed list and the new per-blog sections.
    section = re.search(rf'^### {name}\s*\n(.*?)(?=^### |\Z)', block, re.M | re.S)
    if section:
        return [line for line in section[1].splitlines() if line.startswith('- **[')][:LIMIT]
    return [line for line in block.splitlines()
            if line.startswith('- **[') and f'<sub>{name}</sub>' in line][:LIMIT]


def update_readme(path, collect=collect_posts):
    original = path.read_text(encoding='utf-8')
    if original.count(START) != 1 or original.count(END) != 1:
        raise ValueError('README must contain exactly one blog marker pair')
    before, rest = original.split(START, 1)
    block, after = rest.split(END, 1)
    sections, statuses = [], []
    succeeded = 0
    for name, urls in FEEDS.items():
        posts, error = collect(urls)
        if posts is not None:
            succeeded += 1
            status = f'{name}: updated ({len(posts)} posts).'
            print(status)
        else:
            posts = previous_posts(block, name)
            status = f'{name}: fetch failed; previous posts retained. {error}'
            # Keep workflow annotations on one line even for unexpected errors.
            message = status.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
            print(f'::warning::{message}')
        statuses.append(status)
        sections.append(f'### {name}\n\n' + ('\n'.join(posts) if posts else '_No posts available yet._'))
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as output:
            output.write('### Blog feed update\n\n' + '\n'.join('- ' + html.escape(s) for s in statuses) + '\n')
    if not succeeded:
        print('All feeds failed. README left unchanged.', file=sys.stderr)
        return 1
    updated = before + START + '\n\n' + '\n\n'.join(sections) + '\n\n' + END + after
    if updated != original:
        # Replace only after collecting and rendering all results.
        temporary = path.with_name(path.name + '.tmp')
        temporary.write_text(updated, encoding='utf-8')
        temporary.replace(path)
    return 0


if __name__ == '__main__':
    sys.exit(update_readme(Path('README.md')))
