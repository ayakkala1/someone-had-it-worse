# Someone Had It Worse

**Did anyone have it worse than me today?** A website that finds the unluckiest flight in America for each day, using real federal data, and reports it without smiling.

Inspired by Alaska Airlines 11, Seattle to San Jose, December 21, 2026, whose passengers spent longer sitting on the aircraft before takeoff than flying in it.

## Run it

You need Node 22 or newer and Python 3.10 or newer. No credentials.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
npm --prefix frontend install
npm --prefix frontend run dev
```

Daily reports for January to October 2026 are included. The every-flight lookup is too large to commit, so build it once. The first run downloads about 40 MB:

```bash
.venv/bin/python -m pipeline lookup --days 31
```

The AS11 demonstration is at `/report/demo`. It is rebuilt from a passenger's account with approximate times, and it is labelled everywhere it appears.

## Pipeline

```
python -m pipeline month 2026-10          build daily reports for a month
python -m pipeline auto                   build any month published since the last report
python -m pipeline lookup --days 31       rebuild the every-flight lookup
python -m pipeline live                   snapshot FAA airport conditions
python -m pipeline demo                   rebuild the demonstration
```

```
providers → schema → scoring → awards → storytelling → reporting → static JSON → frontend
```

Commentary is chosen by rules, not a language model. The pipeline stores references into [`templates.json`](pipeline/storytelling/templates.json), and the frontend renders them from the same file. To add a joke, add a string there and rebuild.

| Path | What it is |
|---|---|
| `pipeline/providers/` | One file per data source, behind one interface |
| `pipeline/scoring/` | The Misery Index and its configuration |
| `data/reports/` | One JSON file per day |
| `data/indexes/issues.json` | Permanent issue numbers. Do not edit or delete |
| `frontend/src/` | React, TypeScript, Vite, Tailwind |

## Test

```bash
.venv/bin/python -m pytest -q pipeline
npm --prefix frontend test
```

The frontend tests render every sentence of every published report.

## What the labels mean

- **Historical report**: a complete day from BTS, published about six weeks after its month ends. This is what the front page shows, under its real date.
- **Completed daily report**: a recent day from another provider, with its coverage stated.
- **Live**: FAA airport conditions, hidden once eight hours old.
- **Demonstration data**: not a record of anything.

A missing day is never filled with another one.

## More

- [Data sources and why these ones](docs/data-sources.md)
- [How the Misery Index works](docs/scoring-methodology.md)
- [Deploying to GitHub Pages](docs/deployment.md)

Fonts are Archivo and IBM Plex Mono, both under the SIL Open Font License, included in `frontend/public/fonts`.
