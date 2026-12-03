# AI Wrapped: project notes for Claude Code

This file is the handover from the chat session where the project was designed and built. Read it before changing anything.

## What this is

AI Wrapped is a lead magnet for Integration Lab Services (Charlotte Price, Christchurch, New Zealand). It is a Claude plugin that turns a person's AI chat exports into a tap through HTML story of their year, in the style of a music streaming recap. People get it by filling in a Tally form, which emails them the install steps. The story's last slide invites them to contact Integration Lab Services about AI projects.

The repository is both the plugin marketplace and the public instructions page.

## Layout

```
.claude-plugin/marketplace.json          marketplace listing (name: ai-wrapped)
plugins/ai-wrapped/.claude-plugin/plugin.json
plugins/ai-wrapped/skills/ai-wrapped/
  SKILL.md                               what Claude does when someone asks for their AI Wrapped
  scripts/analyse_exports.py             counts statistics from exports, stdlib only
  scripts/build_story.py                 injects wrapped.json (and assets/cta.json) into the template
  assets/story-template.html             the whole story: CSS, slide builders, pixel engine, PNG export
  assets/cta.json                        wording and link of the last slide
  references/data-schema.md              wrapped.json schema and the generic export format
examples/sample-wrapped.json             invented sample data
examples/sample-story.html               the sample built into a story (rebuild after template changes)
dev/                                     test fixtures and the story checker, not part of the plugin
plugins/ai-wrapped/.claude-plugin/icon.png   plugin icon, the Integration Lab mark drawn from the template's own paths
```

## How it works

1. `analyse_exports.py` reads one or more exports, detects the tool (Claude, ChatGPT, Gemini, Grok, Perplexity, or the generic `ai-wrapped-v1` format), keeps messages from 1 January of the year, and writes `wrapped.draft.json` (counts) and `digest.json` (titles and candidate quotes).
2. Claude completes the judged sections (topics, persona, awards, quotes, funniest, learnings, opportunities) following `SKILL.md`, saving `wrapped.json`.
3. `build_story.py` writes one self contained HTML file.

Rules that must hold: every number is counted, never estimated; quotes are verbatim; nothing leaves the user's session; sensitive topics stay out unless the user asks.

## The story template

One file, no build step, no libraries. Key parts, in order:

- CSS tokens for the Integration Lab brand: signal `#78D6FA`, off white `#F4F4F1`, ash `#C9C9C4`, black `#0F0F0F`, Instrument Sans for display, Fira Sans for text, square corners (chat bubbles are the one exception). Sizes use `--u`, which is 1% of the story width or the 9:16 equivalent of its height, whichever is smaller.
- Slide builders: each `add('icon-<name> <kind>', [...])` call makes one slide. `ORDER` near the mount code sets the running order by icon name.
- The pixel school: 4,200 canvas pixels that live for the whole story. On each slide change they pull into an orb, then pour out to draw that slide's graphics. Targets are read from the page: elements tagged with `data-px` at mount (see the rule list in the mount loop) are painted to an off screen canvas by `PAINT[kind]` and sampled on a grid. With motion on, those elements are made transparent and the pixels are the picture. Words always stay as normal text, above the canvas.
- Timing: `ORB` and `LEAD` constants. The pixels must be in place before a slide's words arrive.
- Reduced motion and saved images use the solid page versions of every graphic, so both must keep looking right.
- Share button: renders the current slide to a 1080 by 1920 PNG by drawing a 9:16 off screen copy of the slide (`shot()`), then opens the system share sheet, or the Claude downloads capability, or a plain download, with an overlay as the last fallback.

Design rules agreed with Charlotte (from her "de-AI" skill): no small uppercase labels, no decorative shapes, no rounded cards or pills, no gradients or glows, headings state the finding, 1 purpose per slide. Copy is UK English with no em dashes, digits for numbers, and plain statements.

## Testing

There is no test suite. Use the helpers in `dev/`:

```bash
S=plugins/ai-wrapped/skills/ai-wrapped/scripts
python3 $S/analyse_exports.py dev/fixtures/* --tz Pacific/Auckland --year 2026 --until 2026-11-30 --out /tmp/work
python3 $S/build_story.py examples/sample-wrapped.json --out examples/sample-story.html
python3 dev/check_story.py examples/sample-story.html   # needs playwright, pillow and a Chrome binary
claude plugin validate . && claude plugin validate plugins/ai-wrapped
```

- `dev/fixtures/` holds invented exports shaped like each tool's real export (Claude zip, ChatGPT, Gemini Takeout, Grok, and 3 Perplexity shapes). With `--year 2026 --until 2026-11-30` the analyser should report 340 conversations and 2,396 messages across 5 tools. The fixtures hold messages dated up to 9 December 2026, so without `--until` the totals depend on the day the command is run.
- `dev/check_story.py` opens the story at 3 screen sizes and reports page errors, slides whose content overflows once settled, and whether the share button produces a 1080 by 1920 PNG. It writes contact sheets to `/tmp/story-check`. Look at them: a clean report does not mean the slides look right.

Short screens: below 620px high the template trims the fixed space above the words and around the dock, so every slide fits at 360 by 560 and 320 by 568. Saved images keep the full spacing. A picture left with less than 48px of room is hidden (`room()` in the template), which removes the gear on the opportunities slide at those sizes, and its pixels leave by the top edge. A phone held on its side shows a note asking for it to be turned upright, because the story is built for portrait.

## What has and has not been verified

- All 5 export readers have been run only on synthetic files shaped like the real exports. None has been run on a real export. Grok and Perplexity formats are undocumented and came from third party write ups.
- The story has been checked in desktop Chrome only, as still frames. Animation feel, frame rate on phones, and the share sheet on iOS are unverified.
- The unique outputs count detects created artifacts in Claude exports and canvas documents in ChatGPT exports. Untested on real data.

## Open tasks

1. Publish the repository at `Integration-Lab-Limited/ai-wrapped` (public). The README and the Tally email already point there.
2. Tally form "Get your AI Wrapped" (form id `dbxKrA`, edit link https://tally.so/forms/dbxKrA/edit, in the CPC workspace because there is no Integration Lab workspace) is built as an unpublished draft: first name, email, AI tools used, optional marketing tick box, a thank you page, brand styling, and a respondent email with the install steps. Charlotte needs to review and publish it. Still to add: the Integration Lab logo (needs a public image link), a reply to address for the email, and a check that the install wording for the Claude apps is right.
3. The last slide needs a destination. Charlotte wants people to fill in a form from the last slide, where the fuller lead details are collected. Build that second Tally form, then put its link in `assets/cta.json` (`url`) and rebuild the sample.
4. Test every reader against real exports, starting with Charlotte's own Claude export, and build her real Wrapped.
5. Check performance and the share button on a real iPhone. If the pixels stutter, lower `COUNT` in the template.
6. Decide whether the busiest month calendar slide stays. Charlotte cut the firsts and extremes slide and may have meant this one too.
7. Consent wording on the form should be checked against New Zealand's Unsolicited Electronic Messages Act and Privacy Act. This is not legal advice.

## Working with Charlotte

- She reads on her phone. Keep replies short, in bullet points, in plain language, UK English, no em dashes, digits for numbers, no emojis.
- She reviews by tapping through the story and sending screenshots with one line notes. Expect many small visual changes in a row.
- Rebuild `examples/sample-story.html` after every template change, and view it before saying a change works.
- Do not publish, send or make anything public without her say so.
