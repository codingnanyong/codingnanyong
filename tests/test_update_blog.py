import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import update_blog as blog


class BlogUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'README.md'
        self.original = (
            '# Profile\n\n' + blog.START + '\n'
            '- **[Old Velog](https://velog.io/old)** <sub>Velog</sub>\n'
            '- **[Old Medium](https://medium.com/old)** <sub>Medium</sub>'
            + blog.END + '\n\n## Stack\n'
        )
        self.path.write_text(self.original)

    def update(self, collect):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return blog.update_readme(self.path, collect)

    def test_partial_outage_retains_failed_feed_and_updates_healthy_feed(self):
        def collect(urls):
            if urls == blog.FEEDS['Velog']:
                return None, 'HTTP 403'
            return ['- **[New Medium](https://medium.com/new)**'], None
        self.assertEqual(self.update(collect), 0)
        updated = self.path.read_text()
        self.assertIn('Old Velog', updated)
        self.assertIn('New Medium', updated)
        self.assertNotIn('Old Medium', updated)
        self.assertTrue(updated.startswith('# Profile\n\n'))
        self.assertTrue(updated.endswith('\n\n## Stack\n'))
        # Repeated failures read the new section format without losing old posts.
        self.update(collect)
        self.assertEqual(self.path.read_text(), updated)

    def test_both_fail_preserves_original_bytes(self):
        self.assertEqual(self.update(lambda urls: (None, 'HTTP 403')), 1)
        self.assertEqual(self.path.read_text(), self.original)

    def test_medium_outage_does_not_block_velog(self):
        def collect(urls):
            if urls == blog.FEEDS['Medium']:
                return None, 'HTTP 503'
            return ['- **[New Velog](https://velog.io/new)**'], None
        self.assertEqual(self.update(collect), 0)
        self.assertIn('New Velog', self.path.read_text())
        self.assertIn('Old Medium', self.path.read_text())
        self.assertNotIn('Old Velog', self.path.read_text())

    def test_recovery_replaces_preserved_posts(self):
        self.update(lambda urls: (['- **[Recovered](https://example.com/post)**'], None))
        self.assertNotIn('Old Velog', self.path.read_text())
        self.assertNotIn('Old Medium', self.path.read_text())

    def test_missing_markers_fails_without_writing(self):
        self.path.write_text('# Profile\n')
        with self.assertRaises(ValueError):
            self.update(lambda urls: self.fail('Must validate before fetching'))
        self.assertEqual(self.path.read_text(), '# Profile\n')

    def test_alternate_endpoint_recovers(self):
        calls = []
        def fetch(url):
            calls.append(url)
            if url == 'primary':
                raise HTTPError(url, 403, 'Forbidden', {}, None)
            return ['post']
        self.assertEqual(blog.collect_posts(('primary', 'alternate'), fetch, lambda _: None), (['post'], None))
        self.assertEqual(calls, ['primary', 'alternate'])

    def test_retries_are_bounded(self):
        def fetch(url):
            raise TimeoutError('timed out')
        delays = []
        posts, error = blog.collect_posts(('primary',), fetch, delays.append)
        self.assertIsNone(posts)
        self.assertIn('timed out', error)
        self.assertEqual(delays, [5, 10])

    def test_invalid_feed_does_not_replace_posts(self):
        for data in (b'<html>Access denied</html>', b'<rss><channel/></rss>', b'not xml'):
            with self.subTest(data=data), patch.object(blog, 'urlopen', return_value=io.BytesIO(data)):
                with self.assertRaises((ValueError, blog.ET.ParseError)):
                    blog.fetch_posts('https://example.com/feed')

    def test_feed_validation_and_markdown_escaping(self):
        data = b'''<rss><channel>
          <item><title>Bad URL</title><link>javascript:alert(1)</link></item>
          <item><title>A [title] &amp; &lt;tag&gt;</title><link>https://example.com/a(b)</link></item>
          <item><title>Duplicate</title><link>https://example.com/a(b)</link></item>
        </channel></rss>'''
        with patch.object(blog, 'urlopen', return_value=io.BytesIO(data)):
            posts = blog.fetch_posts('https://example.com/feed')
        self.assertEqual(len(posts), 1)
        self.assertIn(r'A \[title\] &amp; &lt;tag&gt;', posts[0])
        self.assertIn('https://example.com/a%28b%29', posts[0])


if __name__ == '__main__':
    unittest.main()
