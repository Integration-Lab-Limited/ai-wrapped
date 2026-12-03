---
name: ai-wrapped
description: Builds an AI Wrapped, a tap through HTML story of the user's year with AI tools from 1 January, covering volume, the split between tools, rhythm, top topics, style, best interactions, top quotes and learnings. Works from data exports of Claude, ChatGPT, Gemini, Grok, Perplexity or any other AI tool, alone or combined. Use when the user asks for "AI Wrapped", "my AI Wrapped", "wrap my year with AI", "my AI year in review" or "AI usage recap", or uploads one or more AI tool exports and asks for a recap.
---

# AI Wrapped

Build a personal year in review of the user's conversations with AI tools and deliver it as one self contained HTML story in the Integration Lab house style. The story can cover a single tool or several tools together.

The period always runs from 1 January of the current year to today, unless the user names another year.

## Principles

- Count, never guess. Every number comes from the analyser script or from chats actually read. Leave a field empty rather than estimate it. The story skips any slide with no data.
- Quote verbatim. A quote must appear word for word in the source. Never tidy, merge or invent one.
- Keep it private. All analysis runs locally in the session. Do not send an export anywhere.
- Keep it kind. The tone is warm and plain. Never mock the user.
- Leave sensitive material out. Do not surface health, money, relationship, legal or other personal matters in topics, quotes or awards unless the user asks for them. Prefer work, learning and creative material.
- Stay neutral between tools. Report the split between tools as counted. Do not rank tools by quality.

## Step 1: Find the data

Ask which AI tools the user wants included, then check what they have supplied. The analyser reads these formats and detects each one itself:

| Tool | What to supply |
| --- | --- |
| Claude | The data export .zip, or its `conversations.json` |
| ChatGPT | The data export .zip, or its `conversations.json` |
| Gemini | The Gemini Apps activity from Google Takeout, in JSON format |
| Grok | The grok.com account data download, or its `prod-grok-backend.json` |
| Perplexity | The JSON from Perplexity's data request, or thread JSON saved by an exporter tool |
| Any other tool | Its export converted to the generic format in `references/data-schema.md` |

Each tool's export is requested from that tool's own settings and usually arrives by email. Menu names change, so if the user needs steps, check the tool's current help page instead of reciting them from memory.

For a tool the analyser does not recognise, inspect the export, write a short script that converts it to the generic `ai-wrapped-v1` format, and pass the result with a name, as `Name=path`.

If the user has no export at all, explain in 2 sentences that exports give exact figures, and offer the estimate in Path B. Path B can only cover the assistant this skill is running in.

Confirm the user's time zone if it is not already known, because the rhythm statistics depend on it.

## Step 2, Path A: Analyse the exports

Run the analyser once with every export. It needs only the Python standard library.

```bash
python3 scripts/analyse_exports.py <export> [<export> ...] --tz <IANA time zone> --out ./wrapped-work
```

Optional flags: `--year 2026`, `--until 2026-06-30` to stop counting after that day, `--name "Display Name"`. Prefix a path with `Name=` to set the tool name, for example `Copilot=copilot.json`.

It prints the count for each tool and writes 2 files:

- `wrapped.draft.json`: every counted statistic, already in the story schema, including the split between tools.
- `digest.json`: chat titles by month, the longest chats, repeated short messages and up to 120 candidate quotes, each tagged with its tool.

Tell the user the count for each tool so they can confirm nothing is missing. Do not load a raw export into context in full, because it is usually far too large. To verify a detail, search the file with a short script.

Limits to state where they apply:

- Gemini activity lists single prompts, so the analyser groups prompts less than 30 minutes apart into one conversation.
- The Grok download covers grok.com. Grok used inside the X app is stored with the X account and is not in that file.
- Perplexity has no bulk export in the app. Its data request can take weeks, and its messages may carry only the thread's date, in which case every message in a thread is counted at that date and the time of day statistics for Perplexity are unreliable. Thread files with no dates at all are skipped and reported.

 Messages with no date are skipped and counted in `digest.json`.

## Step 2, Path B: Estimate from past chats

Use this only when no export is available and the session has tools for searching past conversations.

1. List recent chats in pages, working backwards until 1 January or until the tool stops returning results.
2. Record how many chats were actually reached and the earliest date covered.
3. Build `wrapped.json` by hand using the schema in `references/data-schema.md`. Fill only what the sample supports.
4. Set `meta.estimated` to `true`, set `meta.range_start` to the earliest date actually covered, and list only this assistant in `meta.tools`. The story then labels every slide as an estimate.
5. Tell the user plainly what the sample covered and what it missed.

## Step 3: Add the judged sections

Copy `wrapped.draft.json` to `wrapped.json`, then complete the sections that need judgement, using `digest.json` as evidence. Field names and limits are in `references/data-schema.md`.

- `topics`: group the chat titles into 5 plain language topics. `share` is the percentage of titled chats in each group, as a whole number.
- `breakout`: a topic that first appeared partway through the year and grew.
- `made.unique_outputs` is counted by the analyser from files and artifacts it detects, listed in `outputs_detected`. Keep its number. If it is 0, leave it at 0.
- `made.outputs`: up to 4 counts of things made by kind, with plain labels such as "emails drafted", "documents and reports", "spreadsheets" or "diagrams and pages", because the story draws a shape for each from its label, grouped from `outputs_detected` or supported by the titles. Rename raw identifiers in `made.features` into plain names.
- `style.repeated_instruction`: choose from `repeated_short_messages`, verbatim.
- `archetype`: a persona name of 2 to 4 words, a description of at most 2 sentences, and the most common request type: Build, Write, Analyse, Fix, Learn or Plan.
- `best`: 3 awards such as Biggest win, Longest saga and Fastest fix. Use real chat titles. Each is shown on a medal.
- `quotes`: 2 or 3 lines from `candidate_quotes`, verbatim, each under 160 characters, with the date as context.
- `funniest`: the single funniest interaction of the year, with a verbatim line where one exists. Choose something the user would be happy to share, and never humour at their expense.
- `learnings`: exactly 3 entries such as Skill of the year, Aha moment and Learned the hard way. The story shows them as unlocked skills beneath the biggest learning, so keep each title under 5 words.
- `biggest_learning`: the 1 lesson that mattered most across the whole year. Look for a change that shows up over months, such as how requests are framed in January compared with November, and state it in at most 12 words.
- `opportunities`: up to 3 pieces of repeated work that could become a template, an automation or a standing instruction. Each needs a counted fact from the data as `evidence`, such as a repeated message count or a long chat. Leave the list empty when the data shows no repetition. Never write a generic suggestion.
- `closing.line`: 1 short sign off of at most 5 words.

Write all of this copy in plain statements. Avoid dashes, stock promotional words, lists of 3 and "not X but Y" phrasing.

Before building, show the user the chosen quotes, awards, funniest interaction, biggest learning and persona in chat and ask whether anything should be swapped or removed.

## Step 4: Build the story

```bash
python3 scripts/build_story.py ./wrapped-work/wrapped.json --out ai-wrapped.html
```

The script fills `assets/story-template.html`. Do not hand edit the template for one person's story, and do not restyle it: the colours, typefaces and square corners are the Integration Lab brand. Change `wrapped.json` and rebuild.

## Step 5: Deliver

- Deliver `ai-wrapped.html` to the user. Where the session can publish a private web page, publish it there instead so it opens on a phone.
- Give 3 headline findings in chat, then stop. Do not narrate every slide.
- Tell the user that each slide has a share button, which opens the share sheet with the slide as a 1080 by 1920 PNG for stories.
- Remind the user that the story contains their own words and chat titles, so they should look through it before sharing.
- Offer one follow up: swapping quotes or awards.
- The last slide is an invitation from Integration Lab Services, which publishes this plugin. The build script adds it from `assets/cta.json`. If the user asks, say so plainly, and say that nothing from their data is sent to Integration Lab Services. Do not add any sales message in chat.

## Troubleshooting

- "No recognised conversations": the file is not in a format the analyser reads. Convert it to the generic format.
- No conversations in range: check the year and the time zone.
- Counts look low: an export only contains chats that still exist. Deleted chats cannot be counted.
- One tool is missing from the printed counts: its file was not recognised. Pass it again with `Name=path` after converting it.
