"""Render one static, self-contained HTML page from a Board.

No external assets, no network requests, no server. The table is complete
server-side HTML, so the page reads fine with JavaScript off; the small inline
script only adds search, status filtering and column sorting on top.
"""

from __future__ import annotations

import html
import time
from typing import List, Optional

from . import constants as C
from . import model as M

esc = html.escape

CSS = """
:root{
  --bg:#0e1116; --panel:#151b23; --panel2:#1b232d; --line:#28313d;
  --txt:#e6edf3; --dim:#8b98a8; --dim2:#5f6b7a;
  --ok:#3fb950; --warn:#d29922; --bad:#f85149; --info:#58a6ff;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--txt);
  font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased}
.wrap{max-width:1500px;margin:0 auto;padding:28px 22px 60px}
h1{font-size:21px;margin:0 0 4px;font-weight:650;letter-spacing:.2px}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.9px;color:var(--dim);
  margin:30px 0 10px;font-weight:600}
.sub{color:var(--dim);font-size:12.5px}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  font-variant-numeric:tabular-nums}
.top{display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start;justify-content:space-between;
  border-bottom:1px solid var(--line);padding-bottom:16px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.chip{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:999px;
  border:1px solid var(--line);background:var(--panel);font-size:12px;color:var(--dim);
  white-space:nowrap}
.chip b{color:var(--txt);font-weight:600}
.chip.k-ok{border-color:#1d4429;background:#0f2417;color:#7ee787}
.chip.k-info{border-color:#1f3d5c;background:#0d1d2d;color:#9ccfff}
.chip.k-warn{border-color:#4a3a10;background:#241d08;color:#e3b341}
.chip.k-bad{border-color:#5c1f1f;background:#2b1111;color:#ff9b95}
.chip.k-idle{border-color:#2b333d;background:#171d24;color:#8b98a8}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.card-top{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;
  margin-bottom:10px}
.bar{height:7px;border-radius:4px;background:#0b0f14;overflow:hidden;border:1px solid #202832}
.bar>span{display:block;height:100%;background:linear-gradient(90deg,#2ea043,#3fb950)}
.bar.stalled>span{background:linear-gradient(90deg,#8e6d1f,#d29922)}
.bar.broken>span{background:linear-gradient(90deg,#a03030,#f85149)}
.big{display:flex;align-items:baseline;gap:8px;margin:9px 0 8px}
.big .n{font-size:25px;font-weight:650;font-variant-numeric:tabular-nums;letter-spacing:-.5px}
.big .of{color:var(--dim);font-size:13px}
.counts{display:flex;flex-wrap:wrap;gap:6px}
.tag{font-size:11.5px;padding:2px 8px;border-radius:6px;background:var(--panel2);color:var(--dim)}
.tag.ok{color:#7ee787}.tag.info{color:#9ccfff}.tag.bad{color:#ff9b95}.tag.warn{color:#e3b341}
.basis{margin-top:9px;font-size:11.5px;color:var(--dim2)}
.fails{margin-top:9px;font-size:12px;color:#ff9b95;line-height:1.45}
.notice{margin-top:16px;background:#1d1707;border:1px solid #4a3a10;border-radius:10px;
  padding:13px 16px}
.notice-h{font-size:12px;text-transform:uppercase;letter-spacing:.8px;color:#e3b341;
  font-weight:600;margin-bottom:7px}
.notice p{margin:0 0 6px;font-size:12.5px;color:#d8c9a0;line-height:1.55}
.notice code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11.5px;
  color:#e3b341;background:#0b0f14;border:1px solid #3d3310;border-radius:4px;padding:1px 5px}
.notice b{color:#f0e0b8}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center;padding:12px 14px;
  border-bottom:1px solid var(--line);background:var(--panel2)}
.tools input[type=search]{background:#0b0f14;border:1px solid var(--line);color:var(--txt);
  border-radius:7px;padding:6px 10px;font-size:13px;min-width:180px;outline:none}
.tools input[type=search]:focus{border-color:#3d6b96}
.fbtn{background:#0b0f14;border:1px solid var(--line);color:var(--dim);border-radius:7px;
  padding:5px 10px;font-size:12px;cursor:pointer}
.fbtn:hover{color:var(--txt);border-color:#3d4b5c}
.fbtn.on{background:#16324a;border-color:#2f6d9e;color:#cfe8ff}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:8px 11px;border-bottom:1px solid #1d242d;vertical-align:top;
  white-space:nowrap}
th{font-size:11px;text-transform:uppercase;letter-spacing:.7px;color:var(--dim2);font-weight:600;
  background:#121820;position:sticky;top:0;cursor:pointer;user-select:none;z-index:1}
th:hover{color:var(--dim)}
th .arrow{opacity:.45;font-size:10px;margin-left:4px}
tbody tr:hover{background:#121821}
td.detail{white-space:normal;max-width:300px;color:var(--dim);font-size:12.5px}
td.char{font-weight:600}
td.age{color:var(--dim);font-variant-numeric:tabular-nums}
tr.r-failed{background:#1d1011}
tr.r-failed:hover{background:#241315}
tr.stale td{opacity:.62}
tr.stale td.char::after{content:"stale";margin-left:7px;font-size:10px;letter-spacing:.4px;
  text-transform:uppercase;color:#e3b341;border:1px solid #4a3a10;border-radius:4px;padding:1px 4px;
  vertical-align:middle}
.st{display:inline-block;padding:1px 8px;border-radius:6px;font-size:11.5px;font-weight:600}
.st-done{background:#0f2417;color:#7ee787;border:1px solid #1d4429}
.st-working{background:#0d1d2d;color:#9ccfff;border:1px solid #1f3d5c}
.st-failed{background:#2b1111;color:#ff9b95;border:1px solid #5c1f1f}
.st-skipped{background:#241d08;color:#e3b341;border:1px solid #4a3a10}
.st-idle{background:#171d24;color:#8b98a8;border:1px solid #2b333d}
.st-unknown{background:#241d08;color:#e3b341;border:1px solid #4a3a10}
.role{font-size:11.5px;color:var(--dim2)}
.flag{display:inline-block;font-size:11px;color:#c9a227;background:#221c07;border:1px solid #3d3310;
  border-radius:5px;padding:1px 6px;margin:0 4px 3px 0}
.lvl{font-variant-numeric:tabular-nums}
.empty{padding:22px;color:var(--dim);text-align:center}
.legend{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}
.lg{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.lg h3{margin:0 0 8px;font-size:12px;text-transform:uppercase;letter-spacing:.8px;color:var(--dim)}
.lg p{margin:0 0 7px;font-size:12.5px;color:var(--dim);line-height:1.55}
.lg code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:11.5px;color:#9ccfff;
  background:#0b0f14;border:1px solid #1d242d;border-radius:4px;padding:1px 5px}
.src{width:100%;font-size:12px;border-collapse:collapse}
.src td{padding:5px 10px;border-bottom:1px solid #1a212a;color:var(--dim)}
.src td:first-child{font-family:ui-monospace,Menlo,Consolas,monospace;color:#b9c6d4}
.src td.num{text-align:right;font-variant-numeric:tabular-nums}
.src tr.bad td:first-child{color:#ff9b95}
footer{margin-top:34px;padding-top:16px;border-top:1px solid var(--line);color:var(--dim2);
  font-size:11.5px;line-height:1.6}
@media print{
  body{background:#fff;color:#111}
  .panel,.card,.lg{background:#fff;border-color:#ccc}
  .tools{display:none}
  th{background:#f2f2f2;color:#333}
  tr.stale td{opacity:1;color:#777}
}
"""

JS = """
(function(){
  var input=document.getElementById('q');
  var btns=[].slice.call(document.querySelectorAll('.fbtn[data-filter]'));
  var rows=[].slice.call(document.querySelectorAll('#tbl tbody tr'));
  var shown=document.getElementById('shown');
  var active='all';
  function apply(){
    var q=(input&&input.value||'').toLowerCase();
    var n=0;
    rows.forEach(function(r){
      var tags=(r.getAttribute('data-state')||'').split(' ');
      var okState=(active==='all')||tags.indexOf(active)>=0;
      var okText=(!q)||(r.getAttribute('data-text')||'').indexOf(q)>=0;
      var show=okState&&okText;
      r.style.display=show?'':'none';
      if(show){n++;}
    });
    if(shown){shown.textContent=n;}
  }
  if(input){input.addEventListener('input',apply);}
  btns.forEach(function(b){
    b.addEventListener('click',function(){
      active=b.getAttribute('data-filter');
      btns.forEach(function(x){x.classList.remove('on');});
      b.classList.add('on');
      apply();
    });
  });
  var dir={};
  [].slice.call(document.querySelectorAll('#tbl th[data-col]')).forEach(function(th){
    th.addEventListener('click',function(){
      var idx=[].slice.call(th.parentNode.children).indexOf(th);
      var kind=th.getAttribute('data-kind')||'text';
      var asc=!dir[idx];
      dir[idx]=asc;
      var body=document.querySelector('#tbl tbody');
      var list=[].slice.call(body.querySelectorAll('tr'));
      list.sort(function(a,b){
        var av=a.children[idx].getAttribute('data-sort');
        var bv=b.children[idx].getAttribute('data-sort');
        if(av===null){av=a.children[idx].textContent;}
        if(bv===null){bv=b.children[idx].textContent;}
        if(kind==='num'){
          var an=parseFloat(av),bn=parseFloat(bv);
          if(isNaN(an)){an=1e15;}
          if(isNaN(bn)){bn=1e15;}
          return asc?an-bn:bn-an;
        }
        return asc?String(av).localeCompare(String(bv)):String(bv).localeCompare(String(av));
      });
      list.forEach(function(r){body.appendChild(r);});
      [].slice.call(th.parentNode.children).forEach(function(h){
        var a=h.querySelector('.arrow'); if(a){a.textContent='';}
      });
      var ar=th.querySelector('.arrow'); if(ar){ar.textContent=asc?'\\u25b2':'\\u25bc';}
    });
  });
})();
"""


# --------------------------------------------------------------------------- #
# formatting helpers
# --------------------------------------------------------------------------- #
def fmt_age(sec: Optional[float]) -> str:
    if sec is None:
        return "\u2014"
    sec = max(0.0, float(sec))
    if sec < 90:
        return "%.0fs" % sec
    if sec < 5400:
        return "%dm %02ds" % (int(sec // 60), int(sec % 60))
    if sec < 129600:
        return "%dh %02dm" % (int(sec // 3600), int((sec % 3600) // 60))
    return "%dd %02dh" % (int(sec // 86400), int((sec % 86400) // 3600))


def fmt_clock(ts: Optional[float], now: float) -> str:
    if not ts or ts <= 0:
        return "\u2014"
    same_day = time.strftime("%Y-%m-%d", time.localtime(ts)) == time.strftime(
        "%Y-%m-%d", time.localtime(now))
    pattern = "%H:%M:%S" if same_day else "%m-%d %H:%M:%S"
    return time.strftime(pattern, time.localtime(ts))


def fmt_stamp(ts: Optional[float]) -> str:
    if not ts or ts <= 0:
        return "\u2014"
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


def _chip(kind: str, label: str, value: str) -> str:
    return '<span class="chip k-%s">%s <b>%s</b></span>' % (kind, esc(label), esc(value))


def _live_command(board: M.Board) -> Optional[M.Command]:
    """The newest broadcast on disk (switch or reload), if either file exists."""
    candidates = [c for c in (board.switch_command, board.reload_command) if c and c.present]
    if not candidates:
        return None
    return max(candidates, key=lambda c: (c.issued_at, c.cmd_id))


# --------------------------------------------------------------------------- #
# sections
# --------------------------------------------------------------------------- #
def _header(board: M.Board) -> str:
    counts = board.counts()
    mode = board.schedule_mode or "not set"
    if board.schedule_mode == C.SCHEDULE_MODE_AUTO_DST:
        mode = "auto DST"
    lamp = "disabled" if board.lamp_enabled is False else (board.lamp_window or "unknown")
    profile = board.main_profile + ("" if board.main_profile_from_file else " (default)")
    sched = board.job_schedule
    if sched is None or not sched.present:
        sched_text = "not set"
    elif not sched.enabled:
        sched_text = "off"
    else:
        sched_text = "%s \u2192 Job, %s \u2192 N" % (sched.job_start_hm, sched.return_n_hm)
    chips = [
        _chip("idle", "Schedule mode", mode),
        _chip("idle", "Main profile", profile),
        _chip("idle", "Job schedule", sched_text),
        _chip("idle", "Lamp window", lamp),
        _chip("idle", "Roster", "%d accounts \u00b7 %d farm \u00b7 %d stall"
              % (counts["total"], counts["farm"], counts["stall"])),
        _chip("ok" if counts["done"] else "idle", "Done", str(counts["done"])),
        _chip("info" if counts["working"] else "idle", "Working", str(counts["working"])),
        _chip("bad" if counts["failed"] else "idle", "Failed", str(counts["failed"])),
        _chip("warn" if counts["skipped"] else "idle", "Skipped", str(counts["skipped"])),
        _chip("warn" if counts["stale"] else "idle", "Stale", str(counts["stale"])),
    ]
    return (
        '<header class="top">\n'
        '  <div>\n'
        '    <h1>AutoStyria fleet board</h1>\n'
        '    <div class="sub">Read-only snapshot of the phBot Config directory. Generated '
        + esc(fmt_stamp(board.now))
        + ' &middot; <span class="mono">' + esc(board.config_dir) + '</span></div>\n'
        '  </div>\n'
        '  <div class="sub mono" style="text-align:right">plugin ' + esc(C.PLUGIN_VERSION) + '</div>\n'
        '</header>\n'
        '<div class="chips">' + "".join(chips) + '</div>\n'
    )


def _notices(board: M.Board) -> str:
    """Say plainly what this copy of the Config folder cannot show."""
    items = []
    if not board.fleet_dir_present:
        items.append(
            "No <code>%s/</code> folder in this copy, so no character has a progress row. "
            "Every row below reads <b>No report</b> and the fleet summary is empty: this "
            "page is the roster, not a live reading of the fleet." % esc(C.FLEET_STATUS_DIRNAME))
    elif not any(row.fleet is not None for row in board.roster):
        items.append(
            "The <code>%s/</code> folder is there but holds no readable record, so no bot "
            "has reported since the plugin started." % esc(C.FLEET_STATUS_DIRNAME))
    if not board.lamp_dir_present:
        items.append(
            "No <code>%s/</code> folder, so levels and lamp state are unavailable."
            % esc(C.LAMP_STATUS_DIRNAME))
    if not board.settings_dir_present:
        items.append(
            "No <code>%s/</code> settings folder, so per-character settings are unknown "
            "rather than off." % esc(C.STYRIA_SETTINGS_DIRNAME))
    if not board.schedule_mode_from_file or not board.main_profile_from_file:
        missing = [name for name, present in (
            (C.SCHEDULE_MODE_FILENAME, board.schedule_mode_from_file),
            (C.MAIN_PROFILE_FILENAME, board.main_profile_from_file)) if not present]
        items.append(
            "No %s, so the header shows the plugin's own defaults for those."
            % " or ".join("<code>%s</code>" % esc(n) for n in missing))
    if not items:
        return ""
    return (
        '<div class="notice">\n'
        '  <div class="notice-h">What this copy of the Config folder does not contain</div>\n'
        + "".join("  <p>%s</p>\n" % item for item in items)
        + '</div>'
    )


def _command_banner(board: M.Board) -> str:
    live = _live_command(board)
    if live is None:
        return ('<h2>Current command</h2><div class="panel"><div class="empty">'
                'No broadcast command file on disk.</div></div>')
    age = live.age(board.now)
    within = live.within_window(board.now)
    kind = "ok" if within else "warn"
    label = live.kind.capitalize()
    if live.kind == "switch" and live.target:
        label += " \u2192 " + live.target
    if live.schedule_key:
        source = "schedule (" + live.schedule_key + ")"
    elif live.initiator:
        source = "UI button by " + live.initiator
    else:
        source = "unknown"
    if within:
        window = "Inside the plugin's %ds window" % int(C.SWITCH_COMMAND_MAX_AGE_SEC)
    else:
        window = ("Older than the plugin's %ds window, so bots ignore it"
                  % int(C.SWITCH_COMMAND_MAX_AGE_SEC))
    return (
        '<h2>Current command</h2>\n'
        '<div class="panel" style="padding:14px 16px">\n'
        '  <div class="chips" style="margin:0">'
        + _chip(kind, "Command", label)
        + _chip("idle", "cmd_id", str(live.cmd_id))
        + _chip(kind, "Window", "open" if within else "closed")
        + _chip("idle", "Age", fmt_age(age))
        + '</div>\n'
        '  <div class="basis">Issued by ' + esc(source) + ' at ' + esc(fmt_stamp(live.issued_at))
        + ' (' + esc(fmt_age(age)) + ' ago). ' + esc(window) + '.</div>\n'
        '</div>\n'
    )


def _summaries(board: M.Board) -> str:
    if not board.summaries:
        return ('<h2>Fleet summary by command</h2><div class="panel"><div class="empty">'
                'Nothing to summarise: no character has reported a command yet '
                '(the status directory is empty, missing, or every record is unreadable).'
                '</div></div>')
    live = _live_command(board)
    cards = []
    for summary in board.summaries:
        pct = 0.0 if summary.total <= 0 else min(100.0, 100.0 * summary.done / summary.total)
        bar_class = ""
        if summary.failed:
            bar_class = " broken"
        elif summary.working:
            bar_class = " stalled"
        label = summary.op.capitalize()
        if summary.op == "switch" and summary.target:
            label += " \u2192 " + summary.target
        if live is not None and live.cmd_id == summary.cmd_id:
            within = live.within_window(board.now)
            live_chip = _chip("info" if within else "warn", "Live",
                              "window open" if within else "window closed")
        else:
            live_chip = _chip("idle", "Archived", "older command")
        counts = ['<span class="tag ok">%d done</span>' % summary.done]
        if summary.working:
            counts.append('<span class="tag info">%d working</span>' % summary.working)
        if summary.failed:
            counts.append('<span class="tag bad">%d failed</span>' % summary.failed)
        if summary.skipped:
            counts.append('<span class="tag warn">%d skipped</span>' % summary.skipped)
        fails = ""
        if summary.failures:
            shown = summary.failures[:4]
            extra = len(summary.failures) - len(shown)
            text = ", ".join(shown) + ((" +%d more" % extra) if extra > 0 else "")
            fails = '<div class="fails">Failed: ' + esc(text) + '</div>'
        cards.append(
            '<article class="card">\n'
            '  <div class="card-top">\n'
            '    <span class="chip k-info"><b>' + esc(label) + '</b></span>\n'
            '    ' + live_chip + '\n'
            '  </div>\n'
            '  <div class="bar' + bar_class + '"><span style="width:%.1f%%"></span></div>\n' % pct
            + '  <div class="big"><span class="n">' + str(summary.done)
            + '</span><span class="of">/ ' + str(summary.total) + ' done</span></div>\n'
            '  <div class="counts">' + "".join(counts) + '</div>\n'
            '  ' + fails + '\n'
            '  <div class="basis">total = ' + esc(summary.denom_basis)
            + ' &middot; last report '
            + esc(fmt_age(max(0.0, board.now - summary.last_ts)))
            + ' ago &middot; <span class="mono">cmd ' + str(summary.cmd_id) + '</span></div>\n'
            '</article>'
        )
    return '<h2>Fleet summary by command</h2><div class="cards">' + "".join(cards) + '</div>'


def _row_html(row: M.CharRow, board: M.Board) -> str:
    classes = ["r-" + row.state]
    if row.fresh is False:
        classes.append("stale")
    lamp = row.lamp
    if lamp is not None:
        lamp_text = lamp.state or "\u2014"
        if lamp.script:
            lamp_text += " \u00b7 " + lamp.script
        if row.lamp_fresh is False:
            lamp_text += " (old)"
    else:
        lamp_text = "\u2014"
    quest = lamp.quest_state if lamp and lamp.quest_state else "\u2014"
    level = str(row.level) if row.level is not None else "\u2014"
    changed = fmt_clock(row.changed_at, board.now)
    age = fmt_age(row.age_sec)
    detail = row.detail or "\u2014"
    flags = "".join('<span class="flag">%s</span>' % esc(f) for f in row.flags)
    search_text = " ".join(filter(None, [
        row.char, row.server, row.role, row.state_label, row.operation,
        row.target, row.step_label, row.detail, quest, flags,
    ])).lower()

    cells = [
        ('char', 'data-sort="%s"' % esc(row.char.lower()), esc(row.char), True),
        ('role', 'data-sort="%s"' % esc(row.server.lower()), esc(row.server or "\u2014"), False),
        ('role', 'data-sort="%s"' % esc(row.role.lower()), esc(row.role), False),
        ('', 'data-sort="%s"' % esc(row.operation.lower()), esc(row.operation or "\u2014"), False),
        ('', 'data-sort="%s"' % esc(row.target.lower()), esc(row.target or "\u2014"), False),
        ('', 'data-sort="%s"' % esc(row.state),
         '<span class="st st-%s">%s</span>' % (esc(row.state), esc(row.state_label)), False),
        ('', 'data-sort="%s"' % esc(row.step_label.lower()), esc(row.step_label or "\u2014"), False),
        ('detail', 'data-sort="%s"' % esc(detail.lower()), esc(detail), False),
        ('', 'data-sort="%.2f"' % (row.changed_at or 0.0),
         esc(changed) + '<br><span class="age">' + esc(age) + '</span>', False),
        ('lvl', 'data-sort="%d"' % (row.level if row.level is not None else -1), esc(level), False),
        ('', 'data-sort="%s"' % esc(lamp_text.lower()), esc(lamp_text), False),
        ('', 'data-sort="%s"' % esc(quest.lower()), esc(quest), False),
        ('role', '', flags or "\u2014", False),
    ]
    tags = [row.state]
    if row.fresh is False:
        tags.append("stale")
    if row.state in ("failed", "unknown"):
        tags.append("problem")
    out = ['<tr class="%s" data-state="%s" data-text="%s">'
           % (" ".join(classes), esc(" ".join(tags)), esc(search_text))]
    for cls, attrs, content, is_char in cells:
        klass = ' class="%s"' % cls if cls else ""
        out.append("  <td%s %s>%s</td>" % (klass, attrs, content))
    out.append('</tr>')
    return "\n".join(out)


def _table(board: M.Board) -> str:
    if not board.roster:
        return ('<h2>Characters</h2><div class="panel"><div class="empty">'
                'No accounts found. Point <code>--config-dir</code> at the phBot Config '
                'folder that holds <code>&lt;Server&gt;_&lt;Char&gt;.N.json</code>.</div></div>')
    columns = [
        ("Character", "text"), ("Server", "text"), ("Role", "text"), ("Op", "text"),
        ("Target", "text"), ("Status", "text"), ("Step", "text"), ("Detail", "text"),
        ("Changed", "num"), ("Level", "num"), ("Lamp", "text"), ("Quest", "text"),
        ("Flags", None),
    ]
    head = ["<tr>"]
    for name, kind in columns:
        if kind is None:
            head.append("  <th>%s</th>" % name)
        else:
            head.append('  <th data-col data-kind="%s">%s <span class="arrow"></span></th>'
                        % (kind, name))
    head.append("</tr>")
    body = "\n".join(_row_html(row, board) for row in board.roster)
    filters = [("all", "All"), ("problem", "Problems"), ("failed", "Failed"),
               ("working", "Working"), ("skipped", "Skipped"), ("done", "Done"),
               ("stale", "Stale"), ("idle", "No report")]
    buttons = "".join(
        '<button class="fbtn%s" data-filter="%s">%s</button>'
        % (" on" if key == "all" else "", key, label)
        for key, label in filters
    )
    return (
        '<h2>Characters</h2>\n'
        '<div class="panel">\n'
        '  <div class="tools">\n'
        '    <input type="search" id="q" placeholder="Filter rows...">\n'
        '    ' + buttons + '\n'
        '    <span class="sub" style="margin-left:auto"><b id="shown">'
        + str(len(board.roster)) + '</b> of ' + str(len(board.roster)) + ' rows</span>\n'
        '  </div>\n'
        '  <div class="scroll">\n'
        '    <table id="tbl">\n'
        '      <thead>\n      ' + "\n      ".join(head) + '\n      </thead>\n'
        '      <tbody>\n' + body + '\n      </tbody>\n'
        '    </table>\n'
        '  </div>\n'
        '</div>'
    )


def _legend() -> str:
    return """
<h2>How to read this page</h2>
<div class="legend">
  <div class="lg">
    <h3>Where the numbers come from</h3>
    <p>Each bot writes its own file and nothing else, so the board is a fan-in of
       per-character files: <code>AutoStyria_FleetStatus/&lt;char&gt;.json</code> for
       operation progress, <code>AutoStyria_LampStatus/&lt;char&gt;.json</code> for level
       and the lamp quest.</p>
    <p>A character with no status file has not reported since the plugin started, or
       its file was removed. It shows as <b>No report</b>, never as quietly healthy.</p>
  </div>
  <div class="lg">
    <h3>Freshness</h3>
    <p>A row is <b>fresh</b> when its last report is within <b>240&nbsp;s</b>, the
       plugin's own <code>FLEET_STATUS_ACTIVE_WINDOW_SEC</code> &mdash; the same window
       it uses before it stops counting a bot as working. Older rows are dimmed and
       tagged <b>stale</b>; they stay visible, because a bot that stopped reporting is
       exactly what you want to see.</p>
    <p>Lamp data goes stale after <b>600&nbsp;s</b> or when its <code>date</code> is not
       today, matching the plugin's own lamp-status filter.</p>
  </div>
  <div class="lg">
    <h3>Done / total</h3>
    <p>The total is the plugin's own denominator, not a plain count: for a switch to
       Job it is the number of farm characters, otherwise roster size minus skipped.
       When more bots reported than that, the reported count wins. Each card prints its
       own basis, so the arithmetic can be checked.</p>
    <p>An <b>archived</b> card is a command whose file has since been replaced. The
       plugin forgets those; this page keeps them because the records still exist.</p>
  </div>
  <div class="lg">
    <h3>What this page does not do</h3>
    <p>It never writes to the Config folder, never starts or stops a bot, never sends a
       command, and never touches the game or the network. It only reads the files
       listed below, at the moment it was generated.</p>
  </div>
</div>"""


def _provenance(board: M.Board) -> str:
    rows = []
    for ref in board.sources:
        rows.append(
            '<tr class="%s"><td>%s</td><td class="num">%s</td><td class="num">%s</td>'
            '<td>%s</td></tr>'
            % ("bad" if not ref.ok else "", esc(ref.rel),
               esc("{:,}".format(ref.size)) if ref.size else "\u2014",
               esc(fmt_stamp(ref.mtime)),
               esc(ref.note or ("read" if ref.ok else "not found")))
        )
    problems = ""
    if board.problems:
        problems = ('<h2>Notes</h2><div class="panel" style="padding:12px 16px">%s</div>'
                    % "".join('<p class="basis">%s</p>' % esc(p) for p in board.problems))
    return (
        '<h2>Files read</h2>\n'
        '<div class="panel">\n'
        '  <table class="src">\n'
        '    <tr><td>path (relative to Config)</td><td class="num">bytes</td>'
        '<td class="num">modified</td><td>state</td></tr>\n    '
        + "\n    ".join(rows) + '\n'
        '  </table>\n'
        '</div>\n' + problems + '\n'
        '<footer>\n'
        '  Generated ' + esc(fmt_stamp(board.now)) + ' from <span class="mono">'
        + esc(board.config_dir) + '</span>. Record shapes taken from <span class="mono">'
        + esc(C.PLUGIN_SOURCE) + '</span> (plugin pVersion ' + esc(C.PLUGIN_VERSION) + ').\n'
        '  No file in the Config folder was opened for writing; no network request was made.\n'
        '</footer>'
    )


# --------------------------------------------------------------------------- #
# page
# --------------------------------------------------------------------------- #
def render_html(board: M.Board, title: str = "AutoStyria fleet board") -> str:
    counts = board.counts()
    subtitle = "%d/%d done \u00b7 %d failed \u00b7 %d stale" % (
        counts["done"], counts["total"], counts["failed"], counts["stale"])
    body = "\n".join([
        '<div class="wrap">',
        _header(board),
        _notices(board),
        _command_banner(board),
        _summaries(board),
        _table(board),
        _legend(),
        _provenance(board),
        '</div>',
    ])
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>' + esc(title) + '</title>\n'
        '<meta name="description" content="' + esc(subtitle) + '">\n'
        '<style>' + CSS + '</style>\n'
        '</head>\n<body>\n'
        + body +
        '\n<script>' + JS + '</script>\n'
        '</body>\n</html>\n'
    )
