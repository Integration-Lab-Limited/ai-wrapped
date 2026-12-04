/* AI Wrapped analyser for the browser.

   A port of plugins/ai-wrapped/skills/ai-wrapped/scripts/analyse_exports.py. It takes parsed
   JSON documents from one or more AI tool exports, works out which tool each came from, keeps
   messages dated from 1 January of the chosen year, and returns the same two objects the
   Python script writes: the draft story data (counts) and the digest.

   Everything runs on the device. This file makes no network requests.

   Keep this file and the Python script in step. dev/check_parity.js compares their full output
   on the fixtures. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AIWrapped = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  var WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  var CORRECTION = /^\s*(no[,.! ]|nope\b|not quite|that'?s (not|wrong|incorrect)|that is (not|wrong|incorrect)|actually[, ]|you (missed|forgot|didn'?t)|wrong\b|incorrect\b|try again)/i;
  var WORD = /[A-Za-zÀ-ɏ']+/g;
  var TAG = /<[^>]+>/g;
  var HUMAN_ROLES = { human: 1, user: 1 };
  var ASSISTANT_ROLES = { assistant: 1, model: 1, ai: 1, bot: 1 };
  var SESSION_GAP = 30 * 60 * 1000;
  var ISO = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2})(?::?(\d{2})(?::?(\d{2})(?:[.,](\d{1,9}))?)?)?)?\s*(Z|[+-]\d{2}(?::?\d{2})?)?$/i;
  var ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };

  function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
  function str(v) { return v === null || v === undefined ? '' : String(v); }
  // Length in characters, so an emoji counts once as it does in the Python script.
  function size(text) { return /[\uD800-\uDFFF]/.test(text) ? Array.from(text).length : text.length; }
  function squash(text) { var t = str(text).trim(); return t ? t.split(/\s+/).join(' ') : ''; }
  function clip(text, limit) {
    var t = squash(text);
    if (size(t) <= limit) return t;
    return Array.from(t).slice(0, limit - 1).join('').replace(/\s+$/, '') + '…';
  }
  function unescapeHtml(text) {
    return text.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, function (all, code) {
      if (code[0] === '#') {
        var n = code[1] === 'x' || code[1] === 'X' ? parseInt(code.slice(2), 16) : parseInt(code.slice(1), 10);
        try { return String.fromCodePoint(n); } catch (err) { return all; }
      }
      return Object.prototype.hasOwnProperty.call(ENTITIES, code.toLowerCase()) ? ENTITIES[code.toLowerCase()] : all;
    });
  }
  // Whole number percentage, rounding halves to the even number as Python does.
  function roundEven(x) {
    var f = Math.floor(x), d = x - f;
    if (d > 0.5) return f + 1;
    if (d < 0.5) return f;
    return f % 2 ? f + 1 : f;
  }

  /* Returns a time in milliseconds since 1970 from an ISO string or an epoch number, or null. */
  function parseTime(value) {
    if (value === null || value === undefined || value === '') return null;
    if (isObj(value)) {
      var inner = value.$date !== undefined ? value.$date : value.$numberLong;
      if (typeof inner === 'string' && /^-?\d+$/.test(inner)) inner = parseInt(inner, 10);
      return parseTime(inner);
    }
    if (typeof value === 'number') {
      if (!isFinite(value)) return null;
      var ms = value > 1e11 ? value : value * 1000;
      return Math.abs(ms) > 8.64e15 ? null : ms;
    }
    if (typeof value !== 'string') return null;
    var m = ISO.exec(value.trim());
    if (!m) return null;
    var frac = m[7] ? Math.round(parseFloat('0.' + m[7]) * 1000) : 0;
    var t = Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0), frac);
    if (isNaN(t) || new Date(t).getUTCDate() !== +m[3]) return null;
    if (m[8] && m[8].toUpperCase() !== 'Z') {
      var sign = m[8][0] === '-' ? -1 : 1, digits = m[8].slice(1).replace(':', '');
      t -= sign * ((+digits.slice(0, 2)) * 60 + (+digits.slice(2, 4) || 0)) * 60000;
    }
    return t;
  }

  function message(role, text, when, features, attachments, outputs) {
    return { role: role, text: str(text).trim(), when: when, features: features || [], attachments: attachments || 0, outputs: outputs || [] };
  }

  /* Titles of artifacts or files an assistant created in one Claude message. */
  function builtOutputs(blocks) {
    var titles = [];
    blocks.forEach(function (block) {
      if (block.type !== 'tool_use' || !isObj(block.input)) return;
      var name = str(block.name), args = block.input;
      if ((name === 'artifacts' && args.command === 'create') || name === 'create_file') {
        titles.push(str(args.title || args.id || args.path || 'Untitled'));
      }
    });
    return titles;
  }

  // ---------- one reader per format ----------

  function readClaude(data) {
    var out = [];
    data.forEach(function (conv) {
      if (!isObj(conv)) return;
      var messages = [];
      (conv.chat_messages || []).forEach(function (msg) {
        if (!isObj(msg)) return;
        var blocks = (Array.isArray(msg.content) ? msg.content : []).filter(isObj);
        var text = msg.text;
        if (!(typeof text === 'string' && text.trim())) {
          text = blocks.filter(function (b) { return b.type === 'text'; }).map(function (b) { return str(b.text || ''); }).join('\n');
        }
        var role = msg.sender === 'human' ? 'human' : 'assistant';
        var features = blocks.filter(function (b) { return b.type === 'tool_use' && b.name; }).map(function (b) { return str(b.name); });
        var extras = (msg.attachments || []).length + (msg.files || []).length;
        messages.push(message(role, text, parseTime(msg.created_at), features, extras, builtOutputs(blocks)));
      });
      out.push({ title: conv.name || conv.title, messages: messages });
    });
    return out;
  }

  /* grok.com account export, prod-grok-backend.json. Each item wraps a conversation and its responses. */
  function readGrok(data) {
    var out = [];
    (data.conversations || []).forEach(function (item) {
      if (!isObj(item)) return;
      var conv = item.conversation || {}, fallback = parseTime(conv.create_time), messages = [];
      (item.responses || []).forEach(function (wrapped) {
        var resp = isObj(wrapped) ? (wrapped.response !== undefined ? wrapped.response : wrapped) : null;
        if (!isObj(resp)) return;
        var role = HUMAN_ROLES[str(resp.sender || '').toLowerCase()] ? 'human' : 'assistant';
        var images = resp.generated_image_urls || [], files = resp.file_attachments || [];
        var text = typeof resp.message === 'string' ? resp.message : '';
        if (!text.trim() && !images.length && !files.length) return;
        var when = parseTime(resp.create_time);
        messages.push(message(role, text, when === null ? fallback : when, images.length ? ['Image generation'] : [], files.length));
      });
      out.push({ title: conv.title, messages: messages });
    });
    return out;
  }

  /* Perplexity threads saved by a third party exporter as steps. These carry no dates. */
  function readSteps(data) {
    var out = [];
    data.forEach(function (thread) {
      if (!isObj(thread)) return;
      var fallback = parseTime(thread.created_at || thread.createdTime || thread.updated_at), messages = [];
      (thread.steps || []).forEach(function (step) {
        if (!isObj(step)) return;
        var when = parseTime(step.created_at || step.updated_datetime);
        if (when === null) when = fallback;
        if (typeof step.query_str === 'string' && step.query_str.trim()) messages.push(message('human', step.query_str, when));
        if (typeof step.final_response === 'string' && step.final_response.trim()) messages.push(message('assistant', step.final_response, when));
      });
      out.push({ title: thread.title, messages: messages });
    });
    return out;
  }

  function readChatgpt(data) {
    var out = [];
    data.forEach(function (conv) {
      if (!isObj(conv)) return;
      var fallback = parseTime(conv.create_time), messages = [], mapping = isObj(conv.mapping) ? conv.mapping : {};
      Object.keys(mapping).forEach(function (key) {
        var msg = (mapping[key] || {}).message;
        if (!isObj(msg)) return;
        var author = msg.author || {}, role = author.role;
        var when = parseTime(msg.create_time);
        if (when === null) when = fallback;
        if (role === 'tool') {
          if (messages.length && author.name) messages[messages.length - 1].features.push(str(author.name));
          return;
        }
        if (role !== 'user' && role !== 'assistant') return;
        var parts = (msg.content || {}).parts || [];
        var text = parts.filter(function (p) { return typeof p === 'string'; }).join('\n');
        if (role === 'assistant' && str(msg.recipient || '').indexOf('canmore.create') === 0) {
          var doc = null;
          try { doc = JSON.parse(text).name; } catch (err) { doc = null; }
          messages.push(message('assistant', '', when, [], 0, [str(doc || 'Untitled')]));
          return;
        }
        var extras = parts.filter(function (p) { return typeof p !== 'string'; }).length;
        if (!text.trim() && !extras) return;
        messages.push(message(role === 'user' ? 'human' : 'assistant', text, when, [], extras));
      });
      out.push({ title: conv.title, messages: messages });
    });
    return out;
  }

  /* Google Takeout lists single prompts, so group them into sittings. */
  function readGemini(data) {
    var prompts = [];
    data.forEach(function (item) {
      if (!isObj(item)) return;
      var when = parseTime(item.time), title = str(item.title || '');
      if (when === null || !title) return;
      var prompt = title.replace(/^(Prompted|Asked|Said)\s+/, '');
      var reply = (item.safeHtmlItem || []).filter(isObj).map(function (part) { return unescapeHtml(str(part.html || '').replace(TAG, ' ')); }).join(' ');
      prompts.push([when, prompt, reply]);
    });
    prompts.sort(function (a, b) { return a[0] - b[0]; });
    var out = [], current = null;
    prompts.forEach(function (p) {
      if (current === null || p[0] - current.messages[current.messages.length - 1].when > SESSION_GAP) {
        current = { title: clip(p[1], 60), messages: [] };
        out.push(current);
      }
      current.messages.push(message('human', p[1], p[0]));
      if (p[2].trim()) current.messages.push(message('assistant', p[2], p[0]));
    });
    return out;
  }

  function readGeneric(data) {
    var conversations = isObj(data) ? data.conversations : data, out = [];
    (conversations || []).forEach(function (conv) {
      if (!isObj(conv)) return;
      var fallback = parseTime(conv.createdTime || conv.created_at || conv.create_time || conv.lastModifiedTime || conv.updated_at), messages = [];
      (conv.messages || []).forEach(function (msg) {
        if (!isObj(msg)) return;
        var role = str(msg.role || msg.sender || '').toLowerCase();
        if (HUMAN_ROLES[role]) role = 'human';
        else if (ASSISTANT_ROLES[role]) role = 'assistant';
        else return;
        var text = typeof msg.text === 'string' ? msg.text : msg.content;
        var when = parseTime(msg.time || msg.created_at || msg.timestamp);
        messages.push(message(role, typeof text === 'string' ? text : '', when === null ? fallback : when));
      });
      var first = '';
      for (var i = 0; i < messages.length; i++) if (messages[i].role === 'human' && messages[i].text) { first = messages[i].text; break; }
      out.push({ title: conv.title || conv.name || clip(first, 60), tool: conv.tool || conv.source, messages: messages });
    });
    return out;
  }

  /* Returns [tool name, reader] for a parsed JSON document, or null. */
  function detect(data) {
    if (isObj(data)) {
      var convs = data.conversations;
      if (Array.isArray(convs) && convs.length && isObj(convs[0]) && 'responses' in convs[0]) return ['Grok', readGrok];
      if (Array.isArray(data.chat_messages)) {
        // A single thread in one file, as some Perplexity exporters write it.
        var source = str(data.source || '').toLowerCase();
        return [source.indexOf('perplexity') >= 0 ? 'Perplexity' : (data.tool || 'Claude'), function (d) { return readClaude([d]); }];
      }
      if (Array.isArray(data.threads) && data.threads.length) {
        var found = detect(data.threads);
        return found ? [found[0], function (d) { return found[1](d.threads); }] : null;
      }
      if (Array.isArray(convs)) return [data.tool || 'Other AI tool', readGeneric];
    }
    if (!Array.isArray(data) || !data.length) return null;
    var sample = null;
    for (var i = 0; i < data.length; i++) if (isObj(data[i])) { sample = data[i]; break; }
    if (sample === null) return null;
    if ('chat_messages' in sample) return ['Claude', readClaude];
    if ('mapping' in sample) return ['ChatGPT', readChatgpt];
    if ('header' in sample && 'time' in sample && 'title' in sample) {
      var header = str(sample.header || '');
      return [header.indexOf('Gemini') >= 0 || header.indexOf('Bard') >= 0 ? 'Gemini' : (header || 'Google'), readGemini];
    }
    if ('steps' in sample) return ['Perplexity', readSteps];
    if ('messages' in sample) {
      var perplexity = 'isArchived' in sample || 'lastModifiedTime' in sample;
      return [sample.tool || (perplexity ? 'Perplexity' : 'Other AI tool'), readGeneric];
    }
    return null;
  }

  /* Reads the JSON documents of one export. Returns its conversations and the account name, if the export carries one. */
  function load(docs) {
    var conversations = [], name = null;
    docs.forEach(function (doc) {
      var base = str(doc.name).split('/').pop(), data = doc.data;
      if (base === 'users.json' && Array.isArray(data) && data.length && isObj(data[0])) {
        name = data[0].full_name || name;
        return;
      }
      var found = detect(data);
      if (!found) return;
      found[1](data).forEach(function (conv) {
        conv.tool = conv.tool || found[0];
        conversations.push(conv);
      });
    });
    return { conversations: conversations, name: name };
  }

  // ---------- time zones ----------

  /* Returns a function that gives the wall clock parts of a time in the chosen time zone. */
  function clockFor(tz) {
    var fmt = new Intl.DateTimeFormat('en-GB', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' });
    var offsets = new Map();
    function offset(ms) {
      // A zone's offset only changes on the hour, so one lookup per hour is enough.
      var bucket = Math.floor(ms / 3600000), hit = offsets.get(bucket);
      if (hit !== undefined) return hit;
      var p = {};
      fmt.formatToParts(new Date(bucket * 3600000)).forEach(function (part) { p[part.type] = part.value; });
      hit = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour % 24, +p.minute, +p.second) - bucket * 3600000;
      offsets.set(bucket, hit);
      return hit;
    }
    return function (ms) {
      var d = new Date(ms + offset(ms));
      var y = d.getUTCFullYear(), mo = d.getUTCMonth() + 1, day = d.getUTCDate();
      return {
        year: y, month: mo, day: day, hour: d.getUTCHours(), minute: d.getUTCMinutes(),
        weekday: (d.getUTCDay() + 6) % 7,
        date: y + '-' + (mo < 10 ? '0' : '') + mo + '-' + (day < 10 ? '0' : '') + day,
        dayNumber: Math.floor(Date.UTC(y, mo - 1, day) / 86400000)
      };
    };
  }
  function longDate(p) { return p.day + ' ' + MONTHS[p.month - 1]; }
  function two(n) { return (n < 10 ? '0' : '') + n; }

  function counter() {
    var map = new Map();
    return {
      add: function (key, n) { map.set(key, (map.get(key) || 0) + (n === undefined ? 1 : n)); },
      get: function (key) { return map.get(key) || 0; },
      size: function () { return map.size; },
      // Largest first. Ties keep the order they were first seen in.
      common: function (limit) {
        var list = Array.from(map.entries()).sort(function (a, b) { return b[1] - a[1]; });
        return limit === undefined ? list : list.slice(0, limit);
      }
    };
  }
  function firstMax(list) { var best = 0; for (var i = 1; i < list.length; i++) if (list[i] > list[best]) best = i; return best; }
  function matches(text, re) { var m = text.match(re); return m ? m.length : 0; }

  // ---------- statistics ----------

  /* exports: [{ label: optional tool name, docs: [{ name, data }] }]
     options: { tz, year, until: 'YYYY-MM-DD', name, now: milliseconds }
     Returns { draft, digest, tools, undated, unrecognised } or throws an Error with a plain message. */
  function analyse(exports, options) {
    options = options || {};
    var tz = options.tz || 'UTC', clock = clockFor(tz);
    var now = options.now === undefined ? Date.now() : options.now, nowParts = clock(now);
    var year = options.year || nowParts.year;
    var until = options.until || null;
    if (until && !/^\d{4}-\d{2}-\d{2}$/.test(until)) throw new Error('The last day must be a date written as YYYY-MM-DD.');
    if (until && +until.slice(0, 4) < year) throw new Error('The last day must be a date in ' + year + '.');

    var conversations = [], name = options.name || null, unrecognised = [];
    exports.forEach(function (one) {
      var loaded = load(one.docs);
      if (!loaded.conversations.length) { unrecognised.push(one.label || (one.docs[0] && one.docs[0].name) || 'file'); return; }
      loaded.conversations.forEach(function (conv) { if (one.label) conv.tool = one.label; conversations.push(conv); });
      name = name || loaded.name;
    });

    var months = new Array(12).fill(0), weekdays = new Array(7).fill(0), hours = new Array(24).fill(0);
    var perDay = counter(), dayParts = new Map(), openers = counter(), repeated = counter(), features = counter();
    var toolConvs = counter(), toolMsgs = counter(), titlesByMonth = {}, quotes = [], built = new Map(), sizes = [];
    var totals = counter(), undated = 0, firstChat = null, longestMessage = null, shortestQuestion = null, latestNight = null;

    conversations.forEach(function (conv, convIndex) {
      var tool = str(conv.tool || 'Other AI tool'), title = str(conv.title || '').trim() || 'Untitled chat', inRange = [];
      conv.messages.forEach(function (msg) {
        if (msg.when === null || msg.when === undefined) { undated += 1; return; }
        var p = clock(msg.when);
        if (p.year === year && msg.when <= now && (!until || p.date <= until)) inRange.push([msg.when, msg, p]);
      });
      if (!inRange.length) return;
      inRange.sort(function (a, b) { return a[0] - b[0]; });
      var opened = inRange[0];
      totals.add('conversations');
      toolConvs.add(tool);
      toolMsgs.add(tool, inRange.length);
      months[opened[2].month - 1] += 1;
      sizes.push([inRange.length, title, opened[2], tool]);
      var bucket = titlesByMonth[opened[2].month] || (titlesByMonth[opened[2].month] = []);
      if (bucket.length < 60) bucket.push(title);
      if (firstChat === null || opened[0] < firstChat[0]) {
        var firstHuman = '';
        for (var i = 0; i < inRange.length; i++) if (inRange[i][1].role === 'human') { firstHuman = inRange[i][1].text; break; }
        firstChat = [opened[0], title, firstHuman, tool, opened[2]];
      }

      inRange.forEach(function (row) {
        var when = row[0], msg = row[1], p = row[2], text = msg.text;
        totals.add('attachments', msg.attachments);
        msg.features.forEach(function (feature) { features.add(feature); });
        msg.outputs.forEach(function (output) {
          var key = convIndex + '\u0000' + output.trim().toLowerCase();
          if (!built.has(key)) built.set(key, { title: output, chat: title, tool: tool });
        });
        var words = text.match(WORD) || [];
        if (msg.role !== 'human') {
          totals.add('assistant_messages');
          totals.add('assistant_words', words.length);
          return;
        }
        totals.add('human_messages');
        totals.add('human_words', words.length);
        weekdays[p.weekday] += 1;
        hours[p.hour] += 1;
        perDay.add(p.date);
        if (!dayParts.has(p.date)) dayParts.set(p.date, p);
        var lowered = text.toLowerCase();
        totals.add('please', matches(lowered, /\bplease\b/g));
        totals.add('thanks', matches(lowered, /\b(thanks|thank you|cheers|ta)\b/g));
        if (CORRECTION.test(text)) totals.add('corrections');
        if (words.length) {
          openers.add(words[0].toLowerCase());
          if (words.length <= 8) repeated.add(words.map(function (w) { return w.toLowerCase(); }).join(' '));
          if (longestMessage === null || words.length > longestMessage[0]) longestMessage = [words.length, title, when];
          if (/\?$/.test(text.replace(/\s+$/, '')) && (shortestQuestion === null || size(text) < shortestQuestion[3])) {
            shortestQuestion = [clip(text, 120), title, when, size(text)];
          }
        }
        if (p.hour < 5) {
          var minutes = p.hour * 60 + p.minute;
          if (latestNight === null || minutes > latestNight[0]) latestNight = [minutes, p, title];
        }
        var length = size(text);
        if (length >= 30 && length <= 220) quotes.push({ text: squash(text), date: longDate(p), chat: title, tool: tool });
      });
    });

    if (unrecognised.length && !conversations.length) {
      throw new Error('No conversations were recognised in ' + unrecognised.join(', ') + '. The file is not in a format this page reads.');
    }
    if (!totals.get('conversations')) throw new Error('No conversations found between 1 January ' + year + ' and today. Check the year.');

    // Longest run of days in a row with at least 1 message sent.
    var days = Array.from(dayParts.values()).sort(function (a, b) { return a.dayNumber - b.dayNumber; });
    var streak = 0, run = 0, streakEnd = null, previous = null;
    days.forEach(function (d) {
      run = previous !== null && d.dayNumber - previous === 1 ? run + 1 : 1;
      if (run > streak) { streak = run; streakEnd = d; }
      previous = d.dayNumber;
    });

    var busiestDay = perDay.common(1)[0], busiestMonth = firstMax(months), peakWeekday = firstMax(weekdays), peakHour = firstMax(hours);
    sizes.sort(function (a, b) { return b[0] - a[0]; });
    var step = Math.max(1, Math.floor(quotes.length / 120));
    var byTool = toolConvs.common(), toolNames = byTool.map(function (t) { return t[0]; });
    var endDate = nowParts.year > year ? year + '-12-31' : nowParts.date;
    if (until && until < endDate) endDate = until;
    var endLabel = (+endDate.slice(8)) + ' ' + MONTHS[+endDate.slice(5, 7) - 1];
    var conversationsTotal = totals.get('conversations');

    var draft = {
      meta: {
        name: name || '', year: year, range_start: '1 January ' + year, range_end: endLabel + ' ' + year,
        tools: toolNames, estimated: false, source: 'Data exports: ' + toolNames.join(', ')
      },
      volume: {
        conversations: conversationsTotal,
        messages: totals.get('human_messages') + totals.get('assistant_messages'),
        messages_sent: totals.get('human_messages'),
        words_typed: totals.get('human_words'),
        words_received: totals.get('assistant_words'),
        active_days: perDay.size(),
        attachments: totals.get('attachments'),
        months: months,
        busiest_month: { label: MONTHS[busiestMonth], count: months[busiestMonth] },
        busiest_day: { label: longDate(dayParts.get(busiestDay[0])), count: busiestDay[1] }
      },
      by_tool: byTool.map(function (t) {
        return { name: t[0], conversations: t[1], messages: toolMsgs.get(t[0]), share: roundEven(t[1] * 100 / conversationsTotal) };
      }),
      time: {
        weekdays: weekdays, hours: hours, peak_weekday: WEEKDAYS[peakWeekday], peak_hour: peakHour,
        longest_streak: streak, streak_end: streakEnd ? longDate(streakEnd) : '',
        latest_night: latestNight ? { time: two(latestNight[1].hour) + ':' + two(latestNight[1].minute), date: longDate(latestNight[1]), title: latestNight[2] } : null
      },
      made: {
        unique_outputs: built.size, outputs: [],
        features: features.common(5).map(function (f) { return { name: f[0], count: f[1] }; })
      },
      style: {
        opening_words: openers.common(5).map(function (o) { return { word: o[0], count: o[1] }; }),
        repeated_instruction: '', please: totals.get('please'), thanks: totals.get('thanks'), corrections: totals.get('corrections')
      },
      extremes: {
        first_chat: { title: firstChat[1], date: longDate(firstChat[4]) },
        longest_chat: { title: sizes[0][1], messages: sizes[0][0] },
        shortest_question: shortestQuestion ? shortestQuestion[0] : '',
        longest_message_words: longestMessage ? longestMessage[0] : 0
      },
      topics: [], breakout: null, archetype: null, best: [], quotes: [], funniest: null,
      learnings: [], biggest_learning: null, opportunities: [], closing: { line: '' }
    };

    var titles = {};
    Object.keys(titlesByMonth).map(Number).sort(function (a, b) { return a - b; }).forEach(function (m) { titles[MONTHS[m - 1]] = titlesByMonth[m]; });
    var digest = {
      note: 'Material for the assistant to judge. Counts live in wrapped.draft.json.',
      undated_messages_skipped: undated,
      first_message_of_year: clip(firstChat[2], 300),
      titles_by_month: titles,
      longest_chats: sizes.slice(0, 20).map(function (s) { return { title: s[1], messages: s[0], date: longDate(s[2]), tool: s[3] }; }),
      repeated_short_messages: repeated.common(25).filter(function (r) { return r[1] >= 3; }).map(function (r) { return { text: r[0], count: r[1] }; }),
      candidate_quotes: quotes.filter(function (q, i) { return i % step === 0; }).slice(0, 120),
      outputs_detected: Array.from(built.values()).slice(0, 200)
    };

    return { draft: draft, digest: digest, tools: draft.by_tool, undated: undated, unrecognised: unrecognised };
  }

  return { analyse: analyse, detect: detect, parseTime: parseTime };
});
