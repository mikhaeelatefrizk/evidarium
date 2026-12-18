"""Exercise compiled Stract with PLOS metadata. No network, server or model."""
import json
from pathlib import Path
import subprocess
import tempfile

exe = Path("research").resolve()
# Data Provided by PLOS
library = "https://doi.org/10.1371/journal.pone.0351352"
literacy = "https://doi.org/10.1371/journal.pone.0246098"
rows = [
    {"url": library, "title": "Voters reveal public library value: Evidence from US referendums"},
    {"url": literacy, "title": "Development of a web tool to increase research literacy in underserved populations through public library partnerships"},
]


def search(terms, items=rows, reject=False):
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run([str(exe)], cwd=d, text=True, timeout=15,
                           input=json.dumps(dict(terms=terms, rows=items)),
                           capture_output=True, env={"RAYON_NUM_THREADS": "1"})
        if reject:
            assert p.returncode != 0, "Bad input accepted"
            return
        assert p.returncode == 0, ("Unexpected exit", p.returncode)
        return json.loads(p.stdout)


assert search("referendums") == [library]
assert search("literacy") == [literacy]
assert search("volcanology") == []
assert set(search("public library")) == {library, literacy}
search("referendums", rows + rows, reject=True)
search("referendums", [dict(rows[0], url="https://example.org/")], reject=True)
search("site:example.org", reject=True)
print("Stract passed known hits, misses, combined query, duplicate and malformed input checks.")
