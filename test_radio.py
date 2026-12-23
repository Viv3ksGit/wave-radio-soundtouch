import io
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import radio


class DirectoryTests(unittest.TestCase):
    def test_language_and_pagination(self):
        station = dict(url_resolved='https://example.org/live', name='Live',
                       country='Example', codec='MP3', hls=False)
        payload = [station] * 79 + [dict(station, hls=True)]
        with patch.object(radio, 'fetch', return_value=io.BytesIO(json.dumps(payload).encode())) as fetch:
            result = radio.search('Hindi', 'language', 80)
            query = parse_qs(urlsplit(fetch.call_args.args[0]).query)
            self.assertEqual(query['language'], ['hindi'])
            self.assertEqual(query['offset'], ['80'])
            self.assertTrue(result['more'])
            self.assertEqual(len(result['rows']), 1)

    def test_rejects_private_streams(self):
        for url in ['file:///example', 'http://127.0.0.1/', 'http://[::1]/']:
            with self.assertRaises(ValueError):
                radio.public(url)

    def test_unknown_filter(self):
        with self.assertRaises(ValueError):
            radio.search('dance', 'other')

    def test_rejects_credentials(self):
        with self.assertRaises(ValueError):
            radio.public('https://user' + '@example.org/live')

