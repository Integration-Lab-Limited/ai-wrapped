# wrapped.json schema

The story template reads one JSON object. Every section is optional except `meta`. A slide appears only when its section has data, so leave unknown fields empty rather than guess.

A complete example is in `examples/sample-wrapped.json` at the repository root.

## meta (required)

| Field | Type | Notes |
| --- | --- | --- |
| `name` | string | Shown on the cover. May be empty. |
| `year` | number | For example `2026`. |
| `range_start` | string | For example `1 January 2026`. |
| `range_end` | string | For example `3 December 2026`. |
| `tools` | array of strings | The AI tools covered, largest first. Shown on the cover. |
| `estimated` | boolean | `true` when built from a sample of chats. Labels every slide. |
| `sample` | boolean | `true` only for invented demonstration data. |
| `source` | string | Where the data came from. |

## volume

`conversations`, `messages`, `messages_sent`, `words_typed`, `words_received`, `active_days`, `attachments`: numbers.

`months`: array of 12 numbers, conversations started in each month, January first.

`busiest_month`: `{ "label": "November", "count": 163 }`.

`busiest_day`: `{ "label": "14 October", "count": 187 }`, where count is messages sent.

## time

`weekdays`: 7 numbers, Monday first. `hours`: 24 numbers, midnight first. Both count messages the user sent, in the user's time zone.

`peak_weekday`: string. `peak_hour`: number from 0 to 23. `longest_streak`: number of consecutive active days.

`latest_night`: `{ "time": "02:41", "date": "8 August", "title": "Chat title" }` or `null`. The latest message sent between midnight and 5 am.

## topics and breakout

`topics`: up to 5 of `{ "label": "Client projects", "share": 34 }`, largest first. `share` is a whole number percentage.

`breakout`: `{ "label": "...", "note": "..." }` or `null`.

## by_tool

One entry per AI tool, largest first: `{ "name": "Claude", "conversations": 912, "messages": 15120, "share": 71 }`. `share` is the whole number percentage of conversations. The slide appears only when there are 2 or more tools.

## made

`unique_outputs`: number of distinct things built across the year. The analyser counts files and artifacts it can detect being created. Leave it at 0 when nothing was detected, and never estimate it.

`outputs`: up to 4 of `{ "label": "emails drafted", "count": 386 }`, the breakdown by kind.

`features`: up to 3 of `{ "name": "Web search", "count": 912 }`, the tool features the assistants used most.

## style

`opening_words`: `[{ "word": "can", "count": 1420 }]`, most common first word of the user's messages.

`repeated_instruction`: string, verbatim.

`please`, `thanks`, `corrections`: numbers. `corrections` is a rough pattern match and the story labels it as approximate.

## archetype

`{ "name": "The Systems Builder", "description": "2 sentences.", "top_genre": "Build" }`

## best, quotes, learnings

`best`: up to 3 of `{ "award": "Biggest win", "title": "...", "note": "..." }`.

`quotes`: up to 3 of `{ "who": "You", "text": "...", "context": "14 October" }`. Verbatim, under 160 characters.

`learnings`: up to 3 of `{ "label": "Skill of the year", "title": "...", "note": "..." }`.

## funniest and biggest_learning

`funniest`: `{ "title": "...", "text": "verbatim line, optional", "note": "...", "date": "19 June" }` or `null`. The single funniest interaction of the year. `text` must be word for word.

`biggest_learning`: `{ "title": "...", "note": "..." }` or `null`. The 1 lesson that mattered most across the whole year, distinct from the shorter `learnings` list. `title` is a plain statement of at most 12 words.

## extremes

Counted by the analyser and kept in the data, but not shown as a slide at present.

`first_chat`: `{ "title": "...", "date": "1 January" }`.

`longest_chat`: `{ "title": "...", "messages": 212 }`.

`shortest_question`: string. `longest_message_words`: number.

## opportunities

Up to 3 of `{ "evidence": "Asked 41 times", "title": "Weekly client update emails", "note": "..." }`. Repeated work that could become a template, an automation or a standing instruction. `evidence` is a counted fact from the data.

## cta

The closing invitation from the publisher. The build script adds it from `assets/cta.json`, so leave it out of `wrapped.json`. Fields: `heading`, `body`, `label`, `url`, `contact`. The button appears only when `url` is a web address.

## closing

`{ "line": "Same time next year." }`

# Generic export format: ai-wrapped-v1

Convert the export of any AI tool the analyser does not recognise into this shape, then pass it to `analyse_exports.py`.

```json
{
  "format": "ai-wrapped-v1",
  "tool": "Copilot",
  "conversations": [
    {
      "title": "Fix the spreadsheet macro",
      "messages": [
        { "role": "user", "text": "Why does this macro fail?", "time": "2026-03-04T09:00:00Z" },
        { "role": "assistant", "text": "The range is wrong.", "time": "2026-03-04T09:00:20Z" }
      ]
    }
  ]
}
```

`role` is `user` or `assistant`. `time` is an ISO 8601 string or a Unix timestamp, and every message needs one, because undated messages are skipped. A conversation may carry its own `tool` to mix several tools in one file.
