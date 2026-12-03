#!/usr/bin/env python3
"""Analyse exports from one or more AI tools and draft the AI Wrapped data file.

Reads each export (a .zip, a folder, or a .json file), works out which tool it
came from, keeps messages dated from 1 January of the chosen year, and writes:

  wrapped.draft.json  counted statistics in the story schema
  digest.json         titles and candidate quotes for the assistant to judge

Formats read: Claude export, ChatGPT export, Gemini activity from Google
Takeout, Grok export, Perplexity exports, and the generic ai-wrapped-v1 format
for any other tool.

Everything runs locally. Nothing is sent anywhere.

Usage:
  python3 analyse_exports.py claude.zip chatgpt.zip --tz Pacific/Auckland --out ./work
  python3 analyse_exports.py Copilot=copilot.json --tz Europe/London

A path may carry a tool name in front, as Name=path, to override detection.
"""
import argparse
import collections
import datetime as dt
import html
import json
import os
import re
import sys
import zipfile

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

UTC = dt.timezone.utc
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday"]
CORRECTION = re.compile(
    r"^\s*(no[,.! ]|nope\b|not quite|that'?s (not|wrong|incorrect)|"
    r"that is (not|wrong|incorrect)|actually[, ]|you (missed|forgot|didn'?t)|"
    r"wrong\b|incorrect\b|try again)", re.I)
WORD = re.compile(r"[A-Za-zÀ-ɏ']+")
TAG = re.compile(r"<[^>]+>")
HUMAN_ROLES = {"human", "user"}
ASSISTANT_ROLES = {"assistant", "model", "ai", "bot"}
SESSION_GAP = dt.timedelta(minutes=30)


# ---------- reading files ----------

def json_files(path):
    """Yield (name, parsed JSON) for every JSON file in a zip, folder or file."""
    if os.path.isdir(path):
        for root, _dirs, files in os.walk(path):
            for filename in sorted(files):
                if filename.lower().endswith(".json"):
                    try:
                        with open(os.path.join(root, filename), encoding="utf-8") as fh:
                            yield filename, json.load(fh)
                    except (ValueError, OSError):
                        continue
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            for member in sorted(zf.namelist()):
                if member.lower().endswith(".json"):
                    try:
                        yield os.path.basename(member), json.loads(zf.read(member).decode("utf-8"))
                    except ValueError:
                        continue
    else:
        with open(path, encoding="utf-8") as fh:
            yield os.path.basename(path), json.load(fh)


def parse_time(value):
    """Return an aware UTC datetime from an ISO string or epoch number."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        inner = value.get("$date", value.get("$numberLong"))
        if isinstance(inner, str) and inner.lstrip("-").isdigit():
            inner = int(inner)
        return parse_time(inner)
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e11 else value
        try:
            return dt.datetime.fromtimestamp(seconds, UTC)
        except (ValueError, OverflowError, OSError):
            return None
    try:
        stamp = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)


def message(role, text, when, features=(), attachments=0, outputs=()):
    return {"role": role, "text": (text or "").strip(), "when": when,
            "features": list(features), "attachments": attachments, "outputs": list(outputs)}


def built_outputs(blocks):
    """Titles of artifacts or files an assistant created in one Claude message."""
    titles = []
    for block in blocks:
        if block.get("type") != "tool_use" or not isinstance(block.get("input"), dict):
            continue
        name, args = str(block.get("name") or ""), block["input"]
        created = (name == "artifacts" and args.get("command") == "create") or name == "create_file"
        if created:
            titles.append(str(args.get("title") or args.get("id") or args.get("path") or "Untitled"))
    return titles


# ---------- one reader per format ----------

def read_claude(data):
    for conv in data:
        if not isinstance(conv, dict):
            continue
        messages = []
        for msg in conv.get("chat_messages") or []:
            blocks = [b for b in (msg.get("content") or []) if isinstance(b, dict)]
            text = msg.get("text")
            if not (isinstance(text, str) and text.strip()):
                text = "\n".join(str(b.get("text") or "") for b in blocks if b.get("type") == "text")
            role = "human" if msg.get("sender") == "human" else "assistant"
            features = [str(b["name"]) for b in blocks if b.get("type") == "tool_use" and b.get("name")]
            extras = len(msg.get("attachments") or []) + len(msg.get("files") or [])
            messages.append(message(role, text, parse_time(msg.get("created_at")), features, extras,
                                    built_outputs(blocks)))
        yield {"title": conv.get("name") or conv.get("title"), "messages": messages}


def read_grok(data):
    """grok.com account export, prod-grok-backend.json. Each item wraps a conversation and its responses."""
    for item in data.get("conversations") or []:
        if not isinstance(item, dict):
            continue
        conv = item.get("conversation") or {}
        fallback = parse_time(conv.get("create_time"))
        messages = []
        for wrapped in item.get("responses") or []:
            resp = wrapped.get("response", wrapped) if isinstance(wrapped, dict) else None
            if not isinstance(resp, dict):
                continue
            role = "human" if str(resp.get("sender") or "").lower() in HUMAN_ROLES else "assistant"
            images = resp.get("generated_image_urls") or []
            files = resp.get("file_attachments") or []
            text = resp.get("message") if isinstance(resp.get("message"), str) else ""
            if not text.strip() and not images and not files:
                continue
            messages.append(message(role, text, parse_time(resp.get("create_time")) or fallback,
                                    ["Image generation"] if images else (), len(files)))
        yield {"title": conv.get("title"), "messages": messages}


def read_steps(data):
    """Perplexity threads saved by a third party exporter as steps. These carry no dates."""
    for thread in data:
        if not isinstance(thread, dict):
            continue
        fallback = parse_time(thread.get("created_at") or thread.get("createdTime") or thread.get("updated_at"))
        messages = []
        for step in thread.get("steps") or []:
            if not isinstance(step, dict):
                continue
            when = parse_time(step.get("created_at") or step.get("updated_datetime")) or fallback
            if isinstance(step.get("query_str"), str) and step["query_str"].strip():
                messages.append(message("human", step["query_str"], when))
            if isinstance(step.get("final_response"), str) and step["final_response"].strip():
                messages.append(message("assistant", step["final_response"], when))
        yield {"title": thread.get("title"), "messages": messages}


def read_chatgpt(data):
    for conv in data:
        if not isinstance(conv, dict):
            continue
        fallback = parse_time(conv.get("create_time"))
        messages = []
        for node in (conv.get("mapping") or {}).values():
            msg = (node or {}).get("message")
            if not isinstance(msg, dict):
                continue
            author = msg.get("author") or {}
            role = author.get("role")
            when = parse_time(msg.get("create_time")) or fallback
            if role == "tool":
                if messages and author.get("name"):
                    messages[-1]["features"].append(str(author["name"]))
                continue
            if role not in ("user", "assistant"):
                continue
            parts = (msg.get("content") or {}).get("parts") or []
            text = "\n".join(p for p in parts if isinstance(p, str))
            if role == "assistant" and str(msg.get("recipient") or "").startswith("canmore.create"):
                try:
                    doc = json.loads(text).get("name")
                except (ValueError, AttributeError):
                    doc = None
                messages.append(message("assistant", "", when, (), 0, [str(doc or "Untitled")]))
                continue
            extras = sum(1 for p in parts if not isinstance(p, str))
            if not text.strip() and not extras:
                continue
            messages.append(message("human" if role == "user" else "assistant", text, when, (), extras))
        yield {"title": conv.get("title"), "messages": messages}


def read_gemini(data):
    """Google Takeout lists single prompts, so group them into sittings."""
    prompts = []
    for item in data:
        if not isinstance(item, dict):
            continue
        when = parse_time(item.get("time"))
        title = str(item.get("title") or "")
        if not when or not title:
            continue
        prompt = re.sub(r"^(Prompted|Asked|Said)\s+", "", title)
        reply = " ".join(html.unescape(TAG.sub(" ", str(part.get("html") or "")))
                         for part in item.get("safeHtmlItem") or [] if isinstance(part, dict))
        prompts.append((when, prompt, reply))
    prompts.sort(key=lambda p: p[0])
    current = None
    for when, prompt, reply in prompts:
        if current is None or when - current["messages"][-1]["when"] > SESSION_GAP:
            if current:
                yield current
            current = {"title": clip(prompt, 60), "messages": []}
        current["messages"].append(message("human", prompt, when))
        if reply.strip():
            current["messages"].append(message("assistant", reply, when))
    if current:
        yield current


def read_generic(data):
    conversations = data.get("conversations") if isinstance(data, dict) else data
    for conv in conversations or []:
        if not isinstance(conv, dict):
            continue
        fallback = parse_time(conv.get("createdTime") or conv.get("created_at") or conv.get("create_time")
                              or conv.get("lastModifiedTime") or conv.get("updated_at"))
        messages = []
        for msg in conv.get("messages") or []:
            if not isinstance(msg, dict):
                continue
            role = str(msg.get("role") or msg.get("sender") or "").lower()
            if role in HUMAN_ROLES:
                role = "human"
            elif role in ASSISTANT_ROLES:
                role = "assistant"
            else:
                continue
            text = msg.get("text") if isinstance(msg.get("text"), str) else msg.get("content")
            when = parse_time(msg.get("time") or msg.get("created_at") or msg.get("timestamp")) or fallback
            messages.append(message(role, text if isinstance(text, str) else "", when))
        first = next((m["text"] for m in messages if m["role"] == "human" and m["text"]), "")
        yield {"title": conv.get("title") or conv.get("name") or clip(first, 60),
               "tool": conv.get("tool") or conv.get("source"), "messages": messages}


def detect(data):
    """Return (tool name, reader) for a parsed JSON document, or None."""
    if isinstance(data, dict):
        convs = data.get("conversations")
        if isinstance(convs, list) and convs and isinstance(convs[0], dict) and "responses" in convs[0]:
            return "Grok", read_grok
        if isinstance(data.get("chat_messages"), list):
            # A single thread in one file, as some Perplexity exporters write it.
            source = str(data.get("source") or "").lower()
            return ("Perplexity" if "perplexity" in source else data.get("tool") or "Claude"), lambda d: read_claude([d])
        if isinstance(data.get("threads"), list) and data["threads"]:
            found = detect(data["threads"])
            return (found[0], lambda d, reader=found[1]: reader(d["threads"])) if found else None
        if isinstance(convs, list):
            return data.get("tool") or "Other AI tool", read_generic
    if not isinstance(data, list) or not data:
        return None
    sample = next((item for item in data if isinstance(item, dict)), None)
    if sample is None:
        return None
    if "chat_messages" in sample:
        return "Claude", read_claude
    if "mapping" in sample:
        return "ChatGPT", read_chatgpt
    if "header" in sample and "time" in sample and "title" in sample:
        header = str(sample.get("header") or "")
        return ("Gemini" if "Gemini" in header or "Bard" in header else header or "Google"), read_gemini
    if "steps" in sample:
        return "Perplexity", read_steps
    if "messages" in sample:
        perplexity = "isArchived" in sample or "lastModifiedTime" in sample
        return sample.get("tool") or ("Perplexity" if perplexity else "Other AI tool"), read_generic
    return None


def load(spec):
    """Return (conversations, display name or None) for one Name=path argument."""
    label, path = None, spec
    if "=" in spec and not os.path.exists(spec):
        label, path = spec.split("=", 1)
    if not os.path.exists(path):
        sys.exit(f"Not found: {path}")
    conversations, name = [], None
    for filename, data in json_files(path):
        if filename == "users.json" and isinstance(data, list) and data and isinstance(data[0], dict):
            name = data[0].get("full_name") or name
            continue
        found = detect(data)
        if not found:
            continue
        tool, reader = found
        for conv in reader(data):
            conv["tool"] = label or conv.get("tool") or tool
            conversations.append(conv)
    if not conversations:
        sys.exit(f"No recognised conversations in {path}. See references/data-schema.md "
                 "for the generic format that any tool's export can be converted to.")
    return conversations, name


# ---------- statistics ----------

def clip(text, limit):
    text = " ".join(str(text).split())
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
    parser.add_argument("exports", nargs="+", help="export .zip, folder or .json; optionally Name=path")
    parser.add_argument("--tz", default="UTC", help="IANA time zone, e.g. Pacific/Auckland")
    parser.add_argument("--year", type=int, default=None, help="year to wrap (default: current)")
    parser.add_argument("--name", default=None, help="display name for the cover")
    parser.add_argument("--until", default=None, help="last day to count, as YYYY-MM-DD (default: today)")
    parser.add_argument("--out", default=".", help="output folder")
    args = parser.parse_args()

    tz = ZoneInfo(args.tz) if ZoneInfo else UTC
    now = dt.datetime.now(tz)
    year = args.year or now.year
    start = dt.datetime(year, 1, 1, tzinfo=tz)
    end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=tz))
    if args.until:
        try:
            last = dt.date.fromisoformat(args.until)
        except ValueError:
            sys.exit("--until must be a date written as YYYY-MM-DD.")
        end = min(end, dt.datetime(last.year, last.month, last.day, 23, 59, 59, tzinfo=tz))
        if end < start:
            sys.exit(f"--until must be a date in {year}.")

    conversations, name = [], args.name
    for spec in args.exports:
        loaded, found_name = load(spec)
        conversations.extend(loaded)
        name = name or found_name

    months = [0] * 12
    weekdays = [0] * 7
    hours = [0] * 24
    per_day = collections.Counter()
    openers = collections.Counter()
    repeated = collections.Counter()
    features = collections.Counter()
    tool_convs = collections.Counter()
    tool_msgs = collections.Counter()
    titles_by_month = collections.defaultdict(list)
    quotes = []
    built = {}
    sizes = []
    totals = collections.Counter()
    undated = 0
    first_chat = longest_message = shortest_question = latest_night = None

    for conv in conversations:
        tool = str(conv.get("tool") or "Other AI tool")
        title = str(conv.get("title") or "").strip() or "Untitled chat"
        in_range = []
        for msg in conv["messages"]:
            if msg["when"] is None:
                undated += 1
                continue
            when = msg["when"].astimezone(tz)
            if start <= when <= end:
                in_range.append((when, msg))
        if not in_range:
            continue
        in_range.sort(key=lambda pair: pair[0])
        opened = in_range[0][0]
        totals["conversations"] += 1
        tool_convs[tool] += 1
        tool_msgs[tool] += len(in_range)
        months[opened.month - 1] += 1
        sizes.append((len(in_range), title, opened, tool))
        if len(titles_by_month[opened.month]) < 60:
            titles_by_month[opened.month].append(title)
        if first_chat is None or opened < first_chat[0]:
            first_human = next((m["text"] for _, m in in_range if m["role"] == "human"), "")
            first_chat = (opened, title, first_human, tool)

        for when, msg in in_range:
            text = msg["text"]
            totals["attachments"] += msg["attachments"]
            for feature in msg["features"]:
                features[feature] += 1
            for output in msg["outputs"]:
                built.setdefault((id(conv), output.strip().lower()), {"title": output, "chat": title, "tool": tool})
            words = WORD.findall(text)
            if msg["role"] != "human":
                totals["assistant_messages"] += 1
                totals["assistant_words"] += len(words)
                continue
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
                               "chat": title, "tool": tool})

    if not totals["conversations"]:
        sys.exit(f"No conversations found between 1 January {year} and today.")

    streak, streak_end = longest_streak(per_day.keys())
    busiest_day = per_day.most_common(1)[0]
    busiest_month = max(range(12), key=lambda i: months[i])
    peak_weekday = max(range(7), key=lambda i: weekdays[i])
    peak_hour = max(range(24), key=lambda i: hours[i])
    sizes.sort(key=lambda s: s[0], reverse=True)
    step = max(1, len(quotes) // 120)
    tool_names = [t for t, _ in tool_convs.most_common()]

    draft = {
        "meta": {
            "name": name or "",
            "year": year,
            "range_start": f"1 January {year}",
            "range_end": f"{long_date(end)} {year}",
            "tools": tool_names,
            "estimated": False,
            "source": "Data exports: " + ", ".join(tool_names),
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
        "by_tool": [{"name": t, "conversations": c, "messages": tool_msgs[t],
                     "share": round(c * 100 / totals["conversations"])}
                    for t, c in tool_convs.most_common()],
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
        "made": {
            "unique_outputs": len(built),
            "outputs": [],
            "features": [{"name": n, "count": c} for n, c in features.most_common(5)],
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
        "funniest": None,
        "learnings": [],
        "biggest_learning": None,
        "opportunities": [],
        "closing": {"line": ""},
    }

    digest = {
        "note": "Material for the assistant to judge. Counts live in wrapped.draft.json.",
        "undated_messages_skipped": undated,
        "first_message_of_year": clip(first_chat[2], 300),
        "titles_by_month": {MONTHS[m - 1]: titles_by_month[m] for m in sorted(titles_by_month)},
        "longest_chats": [{"title": t, "messages": n, "date": long_date(d), "tool": tool}
                          for n, t, d, tool in sizes[:20]],
        "repeated_short_messages": [{"text": t, "count": c}
                                    for t, c in repeated.most_common(25) if c >= 3],
        "candidate_quotes": quotes[::step][:120],
        "outputs_detected": list(built.values())[:200],
    }

    os.makedirs(args.out, exist_ok=True)
    for filename, payload in (("wrapped.draft.json", draft), ("digest.json", digest)):
        with open(os.path.join(args.out, filename), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"Analysed {totals['conversations']} conversations and "
          f"{draft['volume']['messages']} messages from 1 January {year}.")
    for row in draft["by_tool"]:
        print(f"  {row['name']}: {row['conversations']} conversations, {row['messages']} messages")
    if undated:
        print(f"  Skipped {undated} messages with no date.")
    print(f"Wrote wrapped.draft.json and digest.json to {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
