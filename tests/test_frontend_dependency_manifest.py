import base64
import json
import re
from html.parser import HTMLParser
from pathlib import Path


class ScriptSources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.external = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        source = attributes.get("src", "")
        if tag == "script" and source.startswith("https://"):
            self.external[source] = attributes


def test_frontend_audit_matches_dashboard_script_versions():
    root = Path(__file__).resolve().parents[1]
    audit_dir = root / "frontend-audit"
    manifest = json.loads((audit_dir / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((audit_dir / "package-lock.json").read_text(encoding="utf-8"))
    versions = manifest["dependencies"]
    assert lock["packages"][""]["dependencies"] == versions
    for name, version in versions.items():
        assert lock["packages"][f"node_modules/{name}"]["version"] == version

    parser = ScriptSources()
    parser.feed((root / "templates/index.html").read_text(encoding="utf-8"))
    cdn = "https://cdnjs.cloudflare.com/ajax/libs"
    socket_version = versions["socket.io-client"]
    chart_version = versions["chart.js"]
    assert parser.external.keys() == {
        f"{cdn}/socket.io/{socket_version}/socket.io.min.js",
    }
    analytics = (root / "static/js/analytics.js").read_text(encoding="utf-8")
    chart = dict(re.findall(r"script\.(src|integrity|crossOrigin) = '([^']+)';", analytics))
    assert chart["src"] == f"{cdn}/Chart.js/{chart_version}/chart.umd.min.js"
    for script in (*parser.external.values(), {
        "integrity": chart["integrity"], "crossorigin": chart["crossOrigin"],
    }):
        algorithm, digest = script["integrity"].split("-", maxsplit=1)
        assert algorithm == "sha256"
        assert len(base64.b64decode(digest, validate=True)) == 32
        assert script["crossorigin"] == "anonymous"
