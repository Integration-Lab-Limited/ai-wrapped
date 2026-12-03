---
name: claude-wrapped
description: Builds a Claude Wrapped, a tap through HTML story of the user's year with Claude from 1 January, covering volume, rhythm, top topics, style, best interactions, top quotes and learnings. Use when the user asks for "Claude Wrapped", "my Claude Wrapped", "wrap my year with Claude", "my Claude year in review" or "Claude usage recap", or uploads a Claude data export and asks for a recap.
---

# Claude Wrapped

Build a personal year in review of the user's conversations with Claude, in the style of a music streaming recap, and deliver it as one self contained HTML story.

The period always runs from 1 January of the current year to today, unless the user names another year.

## Principles

- Count, never guess. Every number comes from the analyser script or from chats actually read. Leave a field empty rather than estimate it. The story skips any slide with no data.
- Quote verbatim. A quote must appear word for word in the source. Never tidy, merge or invent one.
- Keep it private. All analysis runs locally in the session. Do not send the export anywhere.
- Keep it kind. The tone is warm and lightly playful. Never mock the user.
- Leave sensitive material out. Do not surface health, money, relationship, legal or other personal matters in topics, quotes or awards unless the user asks for them. Prefer work, learning and creative material.

## Step 1: Find the data

Check whether the user has supplied a Claude data export: a .zip, a folder, or a `conversations.json` file.

- Export supplied: follow Path A.
- No export: explain in 2 sentences that an export gives exact figures and that it is requested from Claude's settings, under privacy, and arrives by email. Offer to continue now with an estimate. If the user wants to continue, follow Path B.

Also confirm the user's time zone if it is not already known, because rhythm statistics depend on it.

## Step 2, Path A: Analyse the export

Run the analyser. It needs only the Python standard library.

```bash
python3 scripts/analyse_export.py <export path> --tz <IANA time zone> --out ./wrapped-work
```

Optional flags: `--year 2026`, `--name "Display Name"`.

It writes 2 files to the output folder:

- `wrapped.draft.json`: every counted statistic, already in the story schema.
- `digest.json`: chat titles by month, the longest chats, repeated short messages and up to 120 candidate quotes.

Read both files. Do not load `conversations.json` into context in full, because it is usually far too large. To verify a detail, search the file for the chat title with a short script.

## Step 2, Path B: Estimate from past chats

Use this only when no export is available and the session has tools for searching past conversations.

1. List recent chats in pages, working backwards until 1 January or until the tool stops returning results.
2. Record how many chats were actually reached and the earliest date covered.
3. Build `wrapped.json` by hand using the schema in `references/data-schema.md`. Fill only what the sample supports: chat counts for the covered period, months, top topics, awards, quotes and learnings.
4. Set `meta.estimated` to `true` and set `meta.range_start` to the earliest date actually covered. The story then labels every slide as an estimate.
5. Tell the user plainly what the sample covered and what it missed. Chats inside Projects are often out of reach from outside those Projects.

If the session has no way to read past chats, say so and ask for the export.

## Step 3: Add the judged sections

Copy `wrapped.draft.json` to `wrapped.json`, then complete the sections that need judgement, using `digest.json` as evidence. Field names and limits are in `references/data-schema.md`.

- `topics`: group the chat titles into 5 plain language topics. `share` is the percentage of titled chats in each group, as a whole number.
- `breakout`: a topic that first appeared partway through the year and grew.
- `tools.outputs`: up to 4 counts of things made, only where the titles or tool counts support them. Rename raw tool identifiers in `tools.skills` into plain names.
- `style.repeated_instruction`: choose from `repeated_short_messages`, verbatim.
- `archetype`: a persona name of 2 to 4 words, a 2 sentence description, and the dominant request type: Build, Write, Analyse, Fix, Learn or Plan.
- `best`: 3 or 4 awards such as Biggest win, Longest saga, Fastest fix and Most ambitious build. Use real chat titles.
- `quotes`: 2 or 3 lines from `candidate_quotes`, verbatim, each under 160 characters, with the date as context.
- `learnings`: 3 or 4 entries such as Skill of the year, Aha moment and Learned the hard way.
- `closing.line`: 1 short sign off of at most 5 words.

Before building, show the user the chosen quotes, awards and persona in chat and ask whether anything should be swapped or removed.

## Step 4: Build the story

```bash
python3 scripts/build_story.py ./wrapped-work/wrapped.json --out claude-wrapped.html
```

The script fills `assets/story-template.html`. Do not hand edit the template for one person's story. Change `wrapped.json` and rebuild.

## Step 5: Deliver

- Deliver `claude-wrapped.html` to the user. Where the session can publish a private web page, publish it there instead so it opens on a phone.
- Give 3 headline findings in chat, then stop. Do not narrate every slide.
- Remind the user that the story contains their own words and chat titles, so they should look through it before sharing.
- Offer one follow up: swapping quotes or awards.

## Troubleshooting

- "Could not find conversations.json": the export may have been unzipped into a nested folder. Point the script at the folder that holds the file.
- No conversations in range: check the year and the time zone.
- Counts look low: the export only contains chats that still exist. Deleted chats cannot be counted.
