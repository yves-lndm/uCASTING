import importlib.util
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('public_text',ROOT/'linux/scripts/check-public-text.py');privacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(privacy)

class PublicTextTests(unittest.TestCase):
    def test_private_paths_and_host_names_block_publication(self):
        path=('/'+'home'+'/example/work/project').encode()
        self.assertIn('personal-home-path',privacy.violations(path,hostname='validation-host'))
        self.assertIn('local-host-name',privacy.violations(b'Built on VALIDATION-HOST',hostname='validation-host'))
    def test_standard_app_paths_and_public_urls_are_allowed(self):
        data=b'~/.local/share/ucasting https://github.com/example/ucasting /chemin/vers/le/depot'
        self.assertEqual(privacy.violations(data,hostname='validation-host'),[])
if __name__=='__main__':unittest.main()
