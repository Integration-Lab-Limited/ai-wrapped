#!/usr/bin/env python3
"""Analyse a Claude data export and draft the Claude Wrapped data file.

Reads the export (a .zip, a folder, or conversations.json), keeps messages
dated from 1 January of the chosen year, and writes two files:

  wrapped.draft.json  counted statistics in the story schema
  digest.json         titles and candidate quotes for Claude to judge

Everything runs locally. Nothing is sent anywhere.

Usage:
  python3 analyse_export.py EXPORT --tz Pacific/Auckland --out ./work
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import sys
import zipfile

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday"]
CORRECTION = re.compile(
    r"^\s*(no[,.! ]|nope\b|not quite|that'?s (not|wrong|incorrect)|"
    r"that is (not|wrong|incorrect)|actually[, ]|you (missed|forgot|didn'?t)|"
    r"wrong\b|incorrect\b|try again)", re.I)
WORD = re.compile(r"[A-Za-zÀ-ɏ']+")


def load_json_from(path, name):
    """Return parsed JSON for `name` from a zip, folder or direct file path."""
    if os.path.isdir(path):
        candidate = os.path.join(path, name)
        if os.path.exists(candidate):
            with open(candidate, encoding="utf-8") as fh:
                return json.load(fh)
        return None
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            for member in zf.namelist():
                if os.path.basename(member) == name:
                    with zf.open(member) as fh:
                        return json.loads(fh.read().decode("utf-8"))
        return None
    if os.path.basename(path) == name or name == "conversations.json":
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return None


def parse_time(value, tz):
    if not value:
        return None
    try:
        stamp = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=dt.timezone.utc)
    return stamp.astimezone(tz)


def message_text(message):
    text = message.get("text")
    if isinstance(text, str) and text.strip():
        return text.strip()
    parts = []
    for block in message.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text") or ""))
    return "\n".join(parts).strip()


def tool_names(message):
    names = []
    for block in message.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            name = block.get("name")
            if name:
                names.append(str(name))
    return names


def clip(text, limit):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def long_date(day):
    return f"{day.day} {MONTHS[day.month - 1]}"


def longest_streak(days):
    best = run = 0
    best_end = previous = None
    for day in sorted(days):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        if run > best:
            best, best_end = run, day
        previous = day
    return best, best_end


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("export", help="export .zip, folder, or conversations.json")
    parser.add_argument("--tz", default="UTC", help="IANA time zone, e.g. Pacific/Auckland")
    parser.add_argument("--year", type=int, default=None, help="year to wrap (default: current)")
    parser.add_argument("--name", default=None, help="display name for the cover")
    parser.add_argument("--out", default=".", help="output folder")
    args = parser.parse_args()

    tz = ZoneInfo(args.tz) if ZoneInfo else dt.timezone.utc
    now = dt.datetime.now(tz)
    year = args.year or now.year
    start = dt.datetime(year, 1, 1, tzinfo=tz)
    end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=tz))

    conversations = load_json_from(args.export, "conversations.json")
    if not isinstance(conversations, list):
        sys.exit("Could not find conversations.json in the export.")

    name = args.name
    if not name:
        users = load_json_from(args.export, "users.json")
        if isinstance(users, list) and users and isinstance(users[0], dict):
            name = users[0].get("full_name") or None

    months = [0] * 12
    weekdays = [0] * 7
    hours = [0] * 24
    per_day = collections.Counter()
    openers = collections.Counter()
    repeated = collections.Counter()
    tools = collections.Counter()
    titles_by_month = collections.defaultdict(list)
    quotes = []
    sizes = []
    totals = collections.Counter()
    first_chat = longest_message = shortest_question = latest_night = None

    for conv in conversations:
        if not isinstance(conv, dict):
            continue
        title = (conv.get("name") or "Untitled chat").strip() or "Untitled chat"
        in_range = []
        for msg in conv.get("chat_messages") or []:
            when = parse_time(msg.get("created_at"), tz)
            if when and start <= when <= end:
                in_range.append((when, msg))
        if not in_range:
            continue
        in_range.sort(key=lambda pair: pair[0])
        opened = in_range[0][0]
        totals["conversations"] += 1
        months[opened.month - 1] += 1
        sizes.append((len(in_range), title, opened))
        if len(titles_by_month[opened.month]) < 60:
            titles_by_month[opened.month].append(title)
        if first_chat is None or opened < first_chat[0]:
            first_human = next((message_text(m) for _, m in in_range
                                if m.get("sender") == "human"), "")
            first_chat = (opened, title, first_human)

        for when, msg in in_range:
            text = message_text(msg)
            totals["attachments"] += len(msg.get("attachments") or []) + len(msg.get("files") or [])
            for tool in tool_names(msg):
                tools[tool] += 1
            if msg.get("sender") != "human":
                totals["assistant_messages"] += 1
                totals["assistant_words"] += len(WORD.findall(text))
                continue
            words = WORD.findall(text)
            totals["human_messages"] += 1
            totals["human_words"] += len(words)
            weekdays[when.weekday()] += 1
            hours[when.hour] += 1
            per_day[when.date()] += 1
            lowered = text.lower()
            totals["please"] += len(re.findall(r"\bplease\b", lowered))
            totals["thanks"] += len(re.findall(r"\b(thanks|thank you|cheers|ta)\b", lowered))
            if CORRECTION.search(text):
                totals["corrections"] += 1
            if words:
                openers[words[0].lower()] += 1
                if len(words) <= 8:
                    repeated[" ".join(w.lower() for w in words)] += 1
                if longest_message is None or len(words) > longest_message[0]:
                    longest_message = (len(words), title, when)
                if text.rstrip().endswith("?") and (
                        shortest_question is None or len(text) < len(shortest_question[0])):
                    shortest_question = (clip(text, 120), title, when)
            if when.hour < 5:
                clock = (when.hour, when.minute)
                if latest_night is None or clock > latest_night[0]:
                    latest_night = (clock, when, title)
            if 30 <= len(text) <= 220:
                quotes.append({"text": " ".join(text.split()), "date": long_date(when),
                               "chat": title})

    if not totals["conversations"]:
        sys.exit(f"No conversations found between 1 January {year} and today.")

    streak, streak_end = longest_streak(per_day.keys())
    busiest_day = per_day.most_common(1)[0]
    busiest_month = max(range(12), key=lambda i: months[i])
    peak_weekday = max(range(7), key=lambda i: weekdays[i])
    peak_hour = max(range(24), key=lambda i: hours[i])
    sizes.sort(reverse=True)
    step = max(1, len(quotes) // 120)

    draft = {
        "meta": {
            "name": name or "",
            "year": year,
            "range_start": f"1 January {year}",
            "range_end": f"{long_date(end)} {year}",
            "estimated": False,
            "source": "Claude data export",
        },
        "volume": {
            "conversations": totals["conversations"],
            "messages": totals["human_messages"] + totals["assistant_messages"],
            "messages_sent": totals["human_messages"],
            "words_typed": totals["human_words"],
            "words_received": totals["assistant_words"],
            "active_days": len(per_day),
            "attachments": totals["attachments"],
            "months": months,
            "busiest_month": {"label": MONTHS[busiest_month], "count": months[busiest_month]},
            "busiest_day": {"label": long_date(busiest_day[0]), "count": busiest_day[1]},
        },
        "time": {
            "weekdays": weekdays,
            "hours": hours,
            "peak_weekday": WEEKDAYS[peak_weekday],
            "peak_hour": peak_hour,
            "longest_streak": streak,
            "streak_end": long_date(streak_end) if streak_end else "",
            "latest_night": ({"time": latest_night[1].strftime("%H:%M"),
                              "date": long_date(latest_night[1]),
                              "title": latest_night[2]} if latest_night else None),
        },
        "tools": {
            "skills": [{"name": n, "count": c} for n, c in tools.most_common(5)],
            "outputs": [],
        },
        "style": {
            "opening_words": [{"word": w, "count": c} for w, c in openers.most_common(5)],
            "repeated_instruction": "",
            "please": totals["please"],
            "thanks": totals["thanks"],
            "corrections": totals["corrections"],
        },
        "extremes": {
            "first_chat": {"title": first_chat[1], "date": long_date(first_chat[0])},
            "longest_chat": {"title": sizes[0][1], "messages": sizes[0][0]},
            "shortest_question": shortest_question[0] if shortest_question else "",
            "longest_message_words": longest_message[0] if longest_message else 0,
        },
        "topics": [],
        "breakout": None,
        "archetype": None,
        "best": [],
        "quotes": [],
        "learnings": [],
        "closing": {"line": ""},
    }

    digest = {
        "note": "Material for Claude to judge. Counts live in wrapped.draft.json.",
        "first_message_of_year": clip(first_chat[2], 300),
        "titles_by_month": {MONTHS[m - 1]: titles_by_month[m] for m in sorted(titles_by_month)},
        "longest_chats": [{"title": t, "messages": n, "date": long_date(d)}
                          for n, t, d in sizes[:20]],
        "repeated_short_messages": [{"text": t, "count": c}
                                    for t, c in repeated.most_common(25) if c >= 3],
        "candidate_quotes": quotes[::step][:120],
    }

    os.makedirs(args.out, exist_ok=True)
    for filename, payload in (("wrapped.draft.json", draft), ("digest.json", digest)):
        with open(os.path.join(args.out, filename), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"Analysed {totals['conversations']} conversations and "
          f"{draft['volume']['messages']} messages from 1 January {year}.")
    print(f"Wrote wrapped.draft.json and digest.json to {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
