# Claude Wrapped

A plugin, named `year-wrapped`, that builds a year in review of your conversations with Claude, as a tap through HTML story. It covers 1 January to today.

This is an independent community project. It is not made or endorsed by Anthropic or Spotify.

## What you get

A single HTML file with up to 13 slides:

- Volume: conversations, messages, words typed and active days
- Month by month, with your busiest month and day
- Your rhythm: peak day and hour, longest streak and latest night
- Top topics and a breakout topic
- Tools and outputs
- Your style: opening words, please and thanks, and your most repeated instruction
- Your Claude persona
- Best interactions, as awards
- Top quotes
- Best learnings
- Firsts and extremes
- A closing summary you can copy

Open `examples/sample-story.html` in a browser to see it with invented sample data.

## Install

In Claude Code:

```
/plugin marketplace add OWNER/year-wrapped
/plugin install year-wrapped@year-wrapped
```

Replace `OWNER` with the GitHub account that hosts this repository.

In the Claude apps, add this repository as a plugin marketplace where your plan allows plugins, then install `year-wrapped` from it.

## Use

1. Request a data export from Claude's settings, under privacy. The download link arrives by email.
2. Start a chat, attach the export file, and say: **Make my Claude Wrapped.**
3. Claude counts the statistics, proposes your quotes, awards and persona for approval, then builds the story.

No export? Claude can build an estimate from the past chats it is able to search. That version is labelled as an estimate on every slide, and it may miss chats kept inside Projects.

## Privacy

- The analysis runs inside your own Claude session. The scripts make no network requests.
- Counts are computed by a script. Quotes are taken word for word from your own messages.
- The story contains your chat titles and your own words. Look through it before you share it.
- `.gitignore` excludes export files and generated stories, so a fork cannot commit them by accident.

## Run the scripts yourself

Python 3.9 or later, with no extra packages.

```bash
cd plugins/year-wrapped/skills/year-wrapped
python3 scripts/analyse_export.py ~/Downloads/export.zip --tz Pacific/Auckland --out ./wrapped-work
# complete the judged sections in wrapped-work/wrapped.draft.json and save as wrapped.json
python3 scripts/build_story.py ./wrapped-work/wrapped.json --out claude-wrapped.html
```

The data format is described in `plugins/year-wrapped/skills/year-wrapped/references/data-schema.md`.

## Repository layout

```
.claude-plugin/marketplace.json     marketplace listing
plugins/year-wrapped/               the plugin
  .claude-plugin/plugin.json
  skills/year-wrapped/
    SKILL.md                        instructions Claude follows
    scripts/analyse_export.py       counts statistics from an export
    scripts/build_story.py          fills the story template
    assets/story-template.html      the story page
    references/data-schema.md       wrapped.json reference
examples/                           invented sample data and story
```

## Licence

MIT. See `LICENSE`.
