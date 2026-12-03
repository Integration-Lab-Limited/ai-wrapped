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

## tools

`skills`: up to 3 of `{ "name": "Web search", "count": 912 }`.

`outputs`: up to 4 of `{ "label": "emails drafted", "count": 386 }`.

## style

`opening_words`: `[{ "word": "can", "count": 1420 }]`, most common first word of the user's messages.

`repeated_instruction`: string, verbatim.

`please`, `thanks`, `corrections`: numbers. `corrections` is a rough pattern match and the story labels it as approximate.

## archetype

`{ "name": "The Systems Builder", "description": "2 sentences.", "top_genre": "Build" }`

## best, quotes, learnings

`best`: up to 4 of `{ "award": "Biggest win", "title": "...", "note": "..." }`.

`quotes`: up to 3 of `{ "who": "You", "text": "...", "context": "14 October" }`. Verbatim, under 160 characters.

`learnings`: up to 4 of `{ "label": "Skill of the year", "title": "...", "note": "..." }`.

## extremes

`first_chat`: `{ "title": "...", "date": "1 January" }`.

`longest_chat`: `{ "title": "...", "messages": 212 }`.

`shortest_question`: string. `longest_message_words`: number.

## closing

`{ "line": "Same time next year." }`
