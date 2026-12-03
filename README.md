# AI Wrapped

By Integration Lab Services.

AI Wrapped builds a year in review of your conversations with AI tools, as a tap through HTML story. It covers 1 January to today, for 1 tool or several together.

This is an independent project. It is not made or endorsed by Anthropic, OpenAI, Google, Microsoft or Spotify.

## What you get

A single HTML file with up to 18 slides:

- Volume: conversations, messages, words typed and active days
- The split between your AI tools
- Month by month, with your busiest month and day
- Your rhythm: peak day and hour, longest streak and latest night
- Top topics and a breakout topic
- Unique outputs built, by kind
- Your style: opening words, please and thanks, and your most repeated instruction
- Your AI persona
- Best interactions, as awards
- Top quotes
- Funniest interaction
- Lessons from the year
- Your biggest learning across the year
- Firsts and extremes
- Repeated work worth turning into a system
- A closing summary you can copy
- An invitation from Integration Lab Services

Every slide has a Save image button. It produces a 1080 by 1920 PNG, the size used by Instagram, Facebook and LinkedIn stories, with the Integration Lab mark in the footer.

The slides are animated: headings rise word by word, headline numbers roll into place like an odometer, rankings sort themselves, and the blue and black slides tile in square by square. People who have reduced motion switched on see every slide at rest.

Open `examples/sample-story.html` in a browser to see it with invented sample data.

## Supported tools

| Tool | What to supply | Status |
| --- | --- | --- |
| Claude | Data export .zip | Tested on synthetic data in the export's shape |
| ChatGPT | Data export .zip | Tested on synthetic data in the export's shape |
| Gemini | Gemini Apps activity from Google Takeout, as JSON | Tested on synthetic data in the export's shape |
| Any other tool | Export converted to the generic format | See `references/data-schema.md` |

Export formats change. If a real export is not recognised, please open an issue with the structure of the file, not its contents.

## Install

AI Wrapped is packaged as a plugin for Claude, which does the analysis. The data it analyses can come from any AI tool.

In Claude Code:

```
/plugin marketplace add OWNER/ai-wrapped
/plugin install ai-wrapped@ai-wrapped
```

Replace `OWNER` with the GitHub account that hosts this repository.

In the Claude apps, add this repository as a plugin marketplace where your plan allows plugins, then install `ai-wrapped` from it.

## Use

1. Request a data export from each AI tool you want included. Each tool offers this in its own settings.
2. Start a chat, attach the export files, and say: **Make my AI Wrapped.**
3. Claude counts the statistics, shows you the count for each tool, proposes your quotes, awards and persona for approval, then builds the story.

No export? Claude can build an estimate from the past chats it is able to search. That version covers Claude only and is labelled as an estimate on every slide.

## Privacy

- The analysis runs inside your own session. The scripts make no network requests.
- Counts are computed by a script. Quotes are taken word for word from your own messages.
- The story contains your chat titles and your own words. Look through it before you share it.
- `.gitignore` excludes export files and generated stories, so a fork cannot commit them by accident.

## About Integration Lab Services

Integration Lab Services implements AI projects for organisations. AI Wrapped is free to use, and its last slide is an invitation to get in touch. Nothing from your data is sent to Integration Lab Services. The wording and link of that slide live in `plugins/ai-wrapped/skills/ai-wrapped/assets/cta.json`.

## Run the scripts yourself

Python 3.9 or later, with no extra packages.

```bash
cd plugins/ai-wrapped/skills/ai-wrapped
python3 scripts/analyse_exports.py ~/Downloads/claude.zip ~/Downloads/chatgpt.zip --tz Pacific/Auckland --out ./wrapped-work
# complete the judged sections in wrapped-work/wrapped.draft.json and save as wrapped.json
python3 scripts/build_story.py ./wrapped-work/wrapped.json --out ai-wrapped.html
```

## Repository layout

```
.claude-plugin/marketplace.json     marketplace listing
plugins/ai-wrapped/                 the plugin
  .claude-plugin/plugin.json
  skills/ai-wrapped/
    SKILL.md                        instructions the assistant follows
    scripts/analyse_exports.py      counts statistics from the exports
    scripts/build_story.py          fills the story template
    assets/story-template.html      the story page, in the Integration Lab style
    references/data-schema.md       wrapped.json and generic export reference
examples/                           invented sample data and story
```

## Licence

MIT. See `LICENSE`. The Integration Lab name and mark remain the property of Integration Lab Services.
