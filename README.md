# AutoStyria fleet board

A read-only status board for a phBot fleet running the AutoStyria plugin.

It reads the plain JSON and text files the plugin already writes into the phBot
`Config` folder, and renders one static HTML page. There is no server, no
network call, no database and no write of any kind into the `Config` folder.

```
python3 -m fleetboard --config-dir "D:\Programs\phBot\Config" --out fleet-board.html
```

Open `fleet-board.html` in any browser. That is the whole workflow.

## What it reads

Every shape below is taken from the plugin source (`autostyria_only.py`,
pVersion 9.7.2). The board does not guess at fields.

| File | Written by | Fields used |
| --- | --- | --- |
| `<Server>_<Char>.N.json` | phBot profile | the roster: one account per file |
| `<Server>_<Char>.Job.json` / `.J.json` | phBot profile | marks a farm character |
| `AutoStyria_FleetStatus/<char>.json` | `FleetStatusTracker.report` | `char, op, cmd_id, target, status, step, detail, ts` |
| `AutoStyria_LampStatus/<char>.json` | `GenieLampEngine._publish_status` | `char, party_key, level, quest_state, state, script, date, ts` |
| `AutoStyria_SwitchCommand.json` | `ProfileSwitchEngine.broadcast_switch` | `command_id, target, issued_at, initiator, schedule_key` |
| `AutoStyria_ReloadCommand.json` | `BroadcastReloadEngine.broadcast_reload` | `command_id, issued_at, initiator` |
| `AutoStyria/AutoStyria_<Srv>_<Char>.json` | `SaveStyriaConfigIfJoined` | `DisablePlugin`, `AllowAutoRegister`, `DisconectAfterStyria`, `ReturnToJobAfterStyria`, `styria days` |
| `AutoParty_ScheduleMode.txt` | `_write_schedule_mode_override` | `summer` / `winter` / `auto_dst` |
| `AutoStyria_MainProfile.txt` | `_write_main_profile_override` | `N` / `Job` |
| `AutoStyria_LampConfig.json` | `GenieLampEngine._write_cfg` | `enabled`, `start_hm`, `end_hm` |
| `AutoStyria_JobSchedule.json` | `AutoJobScheduleEngine._write_state_to_disk` | `enabled`, `job_start_hm`, `return_n_hm`, `last_fired_key` |

Spellings are kept exactly as they appear on disk, including
`IgnoreJobItemEquipmen` (the plugin's key is missing its final `t`).

### Roster rule

A file is an account only when it ends in `.N.json`, contains `_`, and the
character part has no dot. That dot rule is the plugin's own, and it is what
keeps `<char>.AutoStyria.json` and `<char>.Exit.json` out of the roster. Files
that end in `.N.json` but fail the rule are listed under **Notes** rather than
silently dropped.

### Freshness

* A character row is **fresh** when its last report is within **240 s**
  (`FLEET_STATUS_ACTIVE_WINDOW_SEC`). Older rows are dimmed and tagged `stale`,
  and they stay on the page: a bot that stopped reporting is the thing worth
  seeing.
* Lamp rows go stale after **600 s** or when their `date` is not today, which
  is the plugin's own filter in `_read_fresh_statuses`.
* A broadcast command is inside the plugin's **180 s** window
  (`SWITCH_COMMAND_MAX_AGE_SEC`) or it is not; the header says which.
* A record that claims a time more than **300 s** ahead of the reader's clock is
  not trusted: it is marked stale and flagged `Clock mismatch`. The plugin
  timestamps with the same machine clock, so a future timestamp means a clock
  change (or a replayed `--now`), not a healthy bot.

### Done / total

The total is the plugin's denominator, not a plain count:

* reload: `max(roster - skipped, done + failed, 1)`
* switch to Job: `max(farm characters, done + working + failed, 1)`
* switch to N: `max(roster - skipped, done + working + failed, 1)`

The switch-to-Job branch does not subtract skipped characters. That is how the
plugin counts, so the board reproduces it, and every card prints its own basis
so the number can be checked against the table.

One deliberate difference: the plugin forgets a command as soon as its file is
replaced. The board keeps one card per `cmd_id` found in the status folder and
marks the ones that are no longer live as **archived**. A character whose record
belongs to an older broadcast carries an `Earlier command` flag, so its row is
never mistaken for progress on the current one.

## When something is missing

A Config folder is often copied without its subfolders, or without the `.txt`
overrides. The board says so in a notice strip instead of quietly looking fine:

* no `AutoStyria_FleetStatus/` -> every row is `No report` and the page states
  that it is the roster, not a live reading;
* no `AutoStyria_LampStatus/` -> levels and lamp state are unavailable;
* no `AutoStyria/` -> per-character settings are unknown, and the board stops
  printing a `No settings file` flag on every row, which would be noise;
* no `AutoParty_ScheduleMode.txt` or `AutoStyria_MainProfile.txt` -> the header
  shows the plugin's own default and labels it `(default)`.

The **Files read** table at the bottom lists every path with its size and mtime,
or `missing`, so the reason for an empty page is always visible.

## Sharing a board without names

`--redact` replaces every character name with `Char 01`, `Char 02`... and every
server with `Server A`, including party keys, command initiators and filenames
quoted in notes. Numbers, timestamps and states are untouched. Redaction happens
on the parsed board, not on the HTML, so no name can survive in an attribute or
a search string.

## What it never does

* Never opens a file in the `Config` folder for writing. The test suite hashes
  every file before and after a full run and compares.
* Never sends a command, starts or stops a bot, or touches the game.
* Makes no network request. The page has no external CSS, JS, font or image,
  and the tests assert there is no `http://`, `https://`, `<script src` or
  `<link` in the output.
* Writes exactly one thing: the HTML page (and, if asked, a JSON dump) at the
  path you give it.

## Options

```
--config-dir PATH   the phBot Config folder (required)
--out PATH          where to write the page (default fleet-board.html)
--json PATH         also write the parsed board as JSON
--redact            replace character and server names with generic labels
--now TIME          treat this moment as "now" (epoch seconds or ISO 8601)
--title TEXT        page title
--quiet             print nothing on success
```

Exit code `2` means `--config-dir` is not a directory.

## Tests

```
python3 -m unittest discover -s tests -t . -v
```

58 tests over a synthetic `Config` tree built by `tests/make_fixtures.py`, which
writes every payload in the exact shape the plugin writes it. The fixtures cover
a live switch with done, working, failed and skipped rows, a stale row, an
archived row from an earlier broadcast, an unreadable record, stall accounts,
decoys that must not enter the roster, a `J` farm profile, lamp rows with level
0 and with yesterday's date, and HTML in a detail string.

There is also an end-to-end check of the page's own script in a real browser:

```
python3 tests/check_interactive.py
```

It renders the fixture board, clicks each filter button and a column header with
headless Chrome, and asserts the row counts that come back. It skips cleanly if
Chrome is not installed.

## Known limits

* The board sees only what the plugin wrote. A bot that never wrote a status
  file shows as **No report**; the board cannot tell "never started" from
  "file deleted".
* It is a snapshot. Regenerate it to see the fleet again; there is no history
  beyond the records currently on disk.
* Level comes from the lamp status, so it is only as current as that row.
* `detail` is whatever the plugin put there; the board does not interpret it
  beyond the plugin's own four shortenings (Full Bag, No Town/Scroll, Suit
  Error, Party Stuck).
