"""Exercise the local project API without downloading media."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request

STUDIO = Path(__file__).resolve().parents[1] / 'assets' / 'project-studio'


class StudioTest(unittest.TestCase):
    def test_reopen_and_project_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            server = subprocess.Popen(
                [sys.executable, str(STUDIO / 'server.py'), '--port', '0', '--data', folder],
                stdout=subprocess.PIPE, text=True)
            try:
                base = server.stdout.readline().strip().removesuffix('/studio')

                def request(path, data=None):
                    return urllib.request.urlopen(urllib.request.Request(
                        base + path, data, {'Origin': base}), timeout=5)

                with request('/studio') as response:
                    self.assertIn(b'/studio.js', response.read())
                keys = []
                for title in ['alpha', 'beta']:
                    body = json.dumps(dict(title=title, source='')).encode()
                    with request('/api/projects', body) as response:
                        keys.append(json.load(response)['id'])
                with request('/api/projects') as response:
                    self.assertEqual([row['id'] for row in json.load(response)['drafts']], keys[::-1])
                assets = Path(folder) / 'imports' / keys[0]
                assets.mkdir(parents=True)
                (assets / 'status.json').write_text('{"lines":1,"stage":"ready"}')
                (assets / 'transcript.txt').write_text('00:00:00.000  alpha')
                with request('/api/import/' + keys[0] + '/transcript.txt') as response:
                    self.assertIn(b'alpha', response.read())
                with self.assertRaises(urllib.error.HTTPError) as failure:
                    request('/api/import/' + keys[1] + '/transcript.txt')
                self.assertEqual(failure.exception.code, 404)
            finally:
                server.terminate()
                server.wait(timeout=5)
                server.stdout.close()


if __name__ == '__main__':
    unittest.main()
