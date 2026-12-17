# CDR Analyzer Bot

A Telegram bot that combines call exports from several phone systems into one Excel report
with per-agent metrics and a comparison against configurable norms.

Send the bot call-export files (CSV or XLSX), then `/report`. You get a workbook with one sheet
per team, agents grouped by group, and every row coloured by how much of the norm it reaches.

## What it does

- **Detects the export format from its columns**, so the same chat can take files from
  different systems. Supported out of the box:

  | Format | Recognised by columns | Notes |
  |---|---|---|
  | `asterisk` | `src`, `dst`, `billsec` | Standard Asterisk CDR |
  | `hosted_pbx` | `call from`, `call to`, `talk duration` | Caller written as `Name <1001>`; `hh:mm:ss` durations |
  | `generic_csv` | `caller`, `callee`, `duration` | Minimal CSV any system can produce |
  | `summary` | `agent`, `calls`, `talk time` (+ optional `unique numbers`) | Already aggregated per agent |
  | `minutes` | `agent`, `minutes` | Talk time tracked by hand, agent given by name |

  Adding a system is one `CallFormat(...)` entry in `cdr_bot/formats.py`.
- **Maps system ids to people** through a table (local CSV or a Google Sheet), so one agent
  who works in two systems is counted once.
- **Computes per agent:** total calls, "quality" calls (longer than a threshold), talk time,
  unique dialed numbers, and `% of norm` = the average of the call-count % and talk-time %.
- **Colours** `% of norm`: red below 50, yellow below 75, green otherwise.
- **Controls access:** admins manage an allow-list with `/add`, `/del`, `/wl`. An empty list
  means *nobody* but admins, not everybody.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # put your BOT_TOKEN and ADMIN_IDS in it
mkdir -p data && cp sample_data/mapping.csv data/mapping.csv
python bot.py
```

Then try the files in `sample_data/` (fictional data): send them to the bot and run `/report`.

Docker: `docker build -t cdr-bot . && docker run -d --env-file .env -v "$(pwd)/data:/app/data" cdr-bot`

## Mapping table

A header row and one row per agent. `Team` and `Group` are optional; the other columns are named
after the formats above and hold that system's id for the agent (several ids separated by `;`).

```csv
Agent,Team,Group,asterisk,hosted_pbx,generic_csv,summary
Anna Kovalenko,Sales,North,1001,,,
Ivan Melnyk,Sales,North,1002,,3002,
```

Ids are matched exactly (leading zeros ignored). `/missing` lists ids found in the uploaded files
that are not in the table; add them and run `/reload`, no need to upload again.

To read the table from Google Sheets, set `MAPPING_SOURCE=sheets`, `SPREADSHEET_ID` and a
service-account file (see `.env.example`). Share the sheet with the service account's e-mail.

## Commands

| Command | |
|---|---|
| `/report` | Build the Excel report from all files uploaded so far |
| `/status` | Files and records loaded |
| `/missing` | Ids that are not in the mapping |
| `/reload` | Re-read the mapping table |
| `/reset` | Drop uploaded files |
| `/myid` | Show your Telegram id |
| `/wl`, `/add <id> [name]`, `/del <id>` | Access list (admins only) |

## Project layout

```
bot.py               entry point
cdr_bot/
  config.py          settings from environment variables
  parsing.py         extensions and durations from raw cells
  formats.py         supported exports -> one common table
  mapping.py         id -> agent / team / group
  metrics.py         per-agent numbers (pure pandas)
  report.py          Excel workbook
  service.py         per-user state and the report workflow, no Telegram code
  whitelist.py       access list
  telegram_bot.py    Telegram handlers
tests/               pytest suite
sample_data/         fictional exports and mapping for trying it out
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Notes

- Uploaded files are held in memory per user until `/reset` or a restart; nothing about calls is
  written to disk apart from short-lived temporary files that are removed after processing.
- Reports contain per-employee performance data. Keep `ADMIN_IDS` short and treat the bot token
  and `data/whitelist.json` as secrets.
