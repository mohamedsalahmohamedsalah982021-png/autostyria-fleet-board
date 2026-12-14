"""End-to-end check of the page's inline script in a real browser.

Renders the fixture board, injects a probe that clicks the filter buttons and
the sortable headers, and reads the result back out of the DOM with headless
Chrome. Skipped when Chrome is not installed, so the unit suite stays portable.

    python3 tests/check_interactive.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from fleetboard import cli  # noqa: E402
from tests.make_fixtures import build_fixture_dir  # noqa: E402

PROBE = """
<script>
window.addEventListener('load', function(){
  function visible(){
    return [].slice.call(document.querySelectorAll('#tbl tbody tr'))
             .filter(function(r){ return r.style.display !== 'none'; }).length;
  }
  function clickFilter(name){
    var b=document.querySelector('.fbtn[data-filter="'+name+'"]');
    if(b){ b.click(); }
    return visible();
  }
  var out={total:visible(), shown:document.getElementById('shown').textContent};
  out.failed=clickFilter('failed');
  out.problem=clickFilter('problem');
  out.idle=clickFilter('idle');
  out.stale=clickFilter('stale');
  clickFilter('all');
  var q=document.getElementById('q');
  q.value='delta';
  q.dispatchEvent(new Event('input'));
  out.search=visible();
  out.searchShown=document.getElementById('shown').textContent;
  q.value=''; q.dispatchEvent(new Event('input'));
  var th=document.querySelectorAll('#tbl th[data-col]')[0];
  th.click();
  out.firstAfterSort=document.querySelector('#tbl tbody tr').getAttribute('data-text').split(' ')[0];
  document.body.setAttribute('data-probe', JSON.stringify(out));
});
</script>
"""


def chrome_binary():
    for name in ("google-chrome", "chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    return None


def main() -> int:
    chrome = chrome_binary()
    if not chrome:
        print("skipped: no Chrome/Chromium on PATH")
        return 0

    tmp = tempfile.mkdtemp(prefix="fleetboard-e2e-")
    try:
        import time
        now = time.time()
        cfg = build_fixture_dir(tmp, now=now)
        page = os.path.join(tmp, "board.html")
        cli.main(["--config-dir", cfg, "--out", page, "--now", str(now), "--quiet"])

        with open(page, encoding="utf-8") as fh:
            html = fh.read()
        html = html.replace("</body>", PROBE + "</body>")
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(html)

        proc = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=4000", "--dump-dom", "file://" + page],
            capture_output=True, text=True,
        )
        dom = proc.stdout
        match = re.search(r'data-probe="([^"]+)"', dom)
        if not match:
            print("FAIL: the probe never ran (no data-probe attribute in the DOM)")
            return 1
        import html as htmlmod
        result = json.loads(htmlmod.unescape(match.group(1)))
        print(json.dumps(result, indent=2))

        checks = [
            ("all rows visible on load", result["total"] == 11),
            ("counter starts at the full roster", result["shown"].strip() == "11"),
            ("Failed filter shows one row", result["failed"] == 1),
            ("Problems filter shows failed + unreadable", result["problem"] == 2),
            ("No report filter shows the two stall accounts", result["idle"] == 2),
            ("Stale filter shows the two stale rows", result["stale"] == 2),
            ("search narrows to one character", result["search"] == 1),
            ("search updates the counter", result["searchShown"].strip() == "1"),
            ("sorting by character puts the first name first", result["firstAfterSort"] == "alpha"),
        ]
        failed = [name for name, ok in checks if not ok]
        for name, ok in checks:
            print(("  ok   " if ok else "  FAIL ") + name)
        return 1 if failed else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
