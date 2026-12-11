"""Version follows the qualified upstream manifest, including automated rebuilds."""
import json
from pathlib import Path
__version__ = json.loads((Path(__file__).resolve().parents[1]/'upstream.json').read_text())['linux_version']
