#!/usr/bin/env python3
"""Inject tracker.json into dashboard.html (self-contained, no server).

Replaces the content between the /*__TRACKER__*/ and /*__END__*/ markers with
the current tracker data, so opening dashboard.html always shows the latest.
Idempotent — safe to re-run every job-search session.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
tracker = (ROOT / "tracker.json").read_text(encoding="utf-8").strip()
html = (ROOT / "dashboard.html").read_text(encoding="utf-8")

new_html, n = re.subn(
    r"/\*__TRACKER__\*/.*?/\*__END__\*/",
    "/*__TRACKER__*/" + tracker + "/*__END__*/",
    html,
    count=1,
    flags=re.DOTALL,
)
if n != 1:
    raise SystemExit("Could not find the /*__TRACKER__*/.../*__END__*/ markers in dashboard.html")

(ROOT / "dashboard.html").write_text(new_html, encoding="utf-8")
print(f"Injected {len(json.loads(tracker)['companies'])} companies into dashboard.html")
