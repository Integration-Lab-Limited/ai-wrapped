# AI Wrapped

By Integration Lab Services.

AI Wrapped builds a year in review of your conversations with AI tools, as a tap through HTML story. It covers 1 January to today, for 1 tool or several together.

This is an independent project. It is not made or endorsed by Anthropic, OpenAI, Google, Microsoft or Spotify.

## Quick start

1. Add the plugin to Claude, using the steps under Install.
2. Download your data from each AI tool you use. Each tool offers this in its settings.
3. Start a chat, attach the files, and say: **Make my AI Wrapped.**

## Two ways to use it

| | Web page | Claude plugin |
| --- | --- | --- |
| Who it is for | Anyone, with any AI tool | People who use Claude |
| What you need | A browser and your export files | Claude, the plugin and your export files |
| Counted slides: volume, calendar, clock, tools, outputs, writing style | Yes | Yes |
| Judged slides: topics, persona, best lines, funniest moment, awards, learnings, systems | No | Yes |
| Where your data goes | Stays in your browser | Stays in your Claude session |

The web page is at https://integration-lab-limited.github.io/ai-wrapped/. Choose your export files, check the counts, and open your story. It cannot produce the judged slides, because those need an AI to read the chats.

## What you get

A single HTML file with up to 16 slides from the plugin, or the counted slides from the web page. Each slide has 1 purpose and its own animated picture:

- How much you talked: your conversation total, with the other counts arriving as chat bubbles
- When in the year: 12 calendar pages, with your busiest month marked
- When in the day: your most active hour on a 24 hour clock face
- Which AI tools you used, on a podium
- What you talked about: top topics as files in a cabinet drawer
- What you built: unique outputs, with pixels that settle into the shape of each kind
- How you write to AI: your opener, your most repeated instruction, please and thanks, as a message thread
- Your best lines, typed out
- Your funniest moment, as a message that gets a laugh
- Your best chats, each with a medal, under a trophy
- Your AI persona
- What you learned: your biggest learning and the skills you unlocked, in the manner of a game
- What to turn into a system: repeated work worth automating
- A closing summary you can copy
- An invitation from Integration Lab Services

The story is built around one school of 4,200 pixels. Between slides the pixels pull into a turning orb, then pour out to draw the slide they arrive at: the numbers, the podium, the calendar bars, the clock, the files, the medals. The page supplies the words and the layout, and the pixels supply the pictures. People who have reduced motion switched on see every slide at rest.

Every slide has a share button, like the share icon on an iPhone. One tap opens the system share sheet with the slide as a 1080 by 1920 PNG, the size used by Instagram, Facebook and LinkedIn stories, with the Integration Lab mark in the footer.

Open `examples/sample-story.html` in a browser to see it with invented sample data.

## Supported tools

| Tool | What to supply | Status |
| --- | --- | --- |
| Claude | Data export .zip | Tested on synthetic data in the export's shape |
| ChatGPT | Data export .zip | Tested on synthetic data in the export's shape |
| Gemini | Gemini Apps activity from Google Takeout, as JSON | Tested on synthetic data in the export's shape |
| Grok | grok.com account data download | Tested on synthetic data in the export's shape |
| Perplexity | JSON from its data request, or from an exporter tool | Tested on synthetic data in 3 reported shapes |
| Any other tool | Export converted to the generic format | See `references/data-schema.md` |

Grok and Perplexity do not publish their export formats, so those readers follow what people who opened real exports have reported. Grok used inside the X app is not in the grok.com download. Perplexity has no bulk export in the app, and some of its exports carry no dates, in which case those threads are skipped.

Export formats change. If a real export is not recognised, please open an issue with the structure of the file, not its contents.

## Install

AI Wrapped is packaged as a plugin for Claude, which does the analysis. The data it analyses can come from any AI tool.

In Claude Code:

```
/plugin marketplace add Integration-Lab-Limited/ai-wrapped
/plugin install ai-wrapped@ai-wrapped
```

In the Claude apps, add this repository as a plugin marketplace where your plan allows plugins, then install `ai-wrapped` from it.

## Use

1. Request a data export from each AI tool you want included. Each tool offers this in its own settings.
2. Start a chat, attach the export files, and say: **Make my AI Wrapped.**
3. Claude counts the statistics, shows you the count for each tool, proposes your quotes, awards and persona for approval, then builds the story.

No export? Claude can build an estimate from the past chats it is able to search. That version covers Claude only and is labelled as an estimate on every slide.

## Privacy

- The analysis runs inside your own session, or inside your own browser on the web page. The scripts make no network requests, and the web page uploads nothing: its content security policy only lets it load its own files.
- The story and the web page load 2 typefaces from Google Fonts. That request carries no data from your chats.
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
index.html                          the web page, served by GitHub Pages
web/
  analyse.js                        the analyser again, in JavaScript, for the browser
  unzip.js                          reads .zip exports in the browser
  app.js                            the page's behaviour
examples/                           invented sample data and story
```

## Licence

MIT. See `LICENSE`. The Integration Lab name and mark remain the property of Integration Lab Services.
