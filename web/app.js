/* The AI Wrapped web page: reads the chosen export files in the browser, counts them with
   web/analyse.js, and fills the same story template the Claude plugin uses.
   Nothing is uploaded. The only requests are for this page's own files. */
(function () {
  'use strict';

  var TEMPLATE = 'plugins/ai-wrapped/skills/ai-wrapped/assets/story-template.html';
  var CTA = 'plugins/ai-wrapped/skills/ai-wrapped/assets/cta.json';
  var PLACEHOLDER = '__WRAPPED_DATA__';
  // Plain names for the feature identifiers that exports carry.
  var FEATURES = {
    web_search: 'Web search', web_fetch: 'Web pages read', artifacts: 'Artifacts', repl: 'Analysis tool', create_file: 'Files created',
    str_replace: 'File edits', view: 'Files read', bash_tool: 'Code runner', python: 'Code runner', browser: 'Web search', web: 'Web search',
    'dalle.text2im': 'Image generation', bio: 'Memory', conversation_search: 'Past chat search', recent_chats: 'Past chat search'
  };

  function $(id) { return document.getElementById(id); }
  var pick = $('pick'), input = $('files'), statusLine = $('status'), result = $('result');
  var chosen = [], loaded = [], current = null, storyUrl = null, busy = 0;

  function say(text, bad) { statusLine.textContent = text || ''; statusLine.classList.toggle('bad', !!bad); }
  function fmt(n) { return Number(n).toLocaleString('en-NZ'); }
  function plain(name) {
    if (Object.prototype.hasOwnProperty.call(FEATURES, name)) return FEATURES[name];
    if (name.indexOf('canmore') === 0) return 'Canvas';
    var words = name.replace(/[._-]+/g, ' ').trim();
    return words ? words[0].toUpperCase() + words.slice(1) : name;
  }

  // ---------- defaults ----------
  var zone = 'UTC';
  try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'; } catch (err) {}
  $('tz').value = zone;
  $('year').value = new Date().getFullYear();
  try {
    Intl.supportedValuesOf('timeZone').forEach(function (z) { var o = document.createElement('option'); o.value = z; $('zones').append(o); });
  } catch (err) {}

  // ---------- reading files ----------
  function read(file) {
    if (/\.zip$/i.test(file.name)) return AIWrappedZip.jsonFiles(file);
    return file.text().then(function (text) {
      try { return [{ name: file.name, data: JSON.parse(text) }]; }
      catch (err) { throw new Error(file.name + ' is not a JSON file this page can read.'); }
    });
  }

  function take(list) {
    var files = Array.prototype.slice.call(list || []).filter(function (f) { return /\.(zip|json)$/i.test(f.name); });
    if (!files.length) { say('Choose a .zip or .json export file.', true); return; }
    chosen = files;
    var ticket = ++busy;
    result.hidden = true;
    say('Reading ' + (files.length === 1 ? files[0].name : files.length + ' files') + '. Large exports can take a minute.');
    var out = [];
    files.reduce(function (chain, file) {
      return chain.then(function () { return read(file); }).then(function (docs) { out.push({ file: file.name, docs: docs }); });
    }, Promise.resolve()).then(function () {
      if (ticket !== busy) return;
      loaded = out;
      $('hint').textContent = files.map(function (f) { return f.name; }).join(', ');
      count();
    }).catch(function (err) {
      if (ticket !== busy) return;
      loaded = [];
      say(reason(err), true);
    });
  }

  function reason(err) {
    var text = err && err.message ? err.message : String(err);
    if (/memory|allocation|invalid string length|too large/i.test(text)) return 'This export is too large for the browser to read. The Claude plugin can handle it.';
    return text;
  }

  // ---------- counting ----------
  function count() {
    if (!loaded.length) return;
    var tz = $('tz').value.trim() || zone, year = parseInt($('year').value, 10);
    try { new Intl.DateTimeFormat('en-GB', { timeZone: tz }); }
    catch (err) { result.hidden = true; say('That time zone was not recognised. Write it like Pacific/Auckland.', true); return; }
    if (!(year >= 2000 && year <= 2100)) { result.hidden = true; say('Write the year as 4 digits.', true); return; }
    try {
      current = AIWrapped.analyse(loaded.map(function (e) { return { label: null, docs: e.docs }; }), { tz: tz, year: year });
    } catch (err) {
      current = null; result.hidden = true; say(reason(err), true); return;
    }
    if (current.draft.meta.name && !$('name').value) $('name').value = current.draft.meta.name;
    var rows = $('rows'); rows.textContent = '';
    current.tools.forEach(function (t) {
      var tr = document.createElement('tr');
      [t.name, fmt(t.conversations), fmt(t.messages)].forEach(function (v) { var td = document.createElement('td'); td.textContent = v; tr.append(td); });
      rows.append(tr);
    });
    $('totalC').textContent = fmt(current.draft.volume.conversations);
    $('totalM').textContent = fmt(current.draft.volume.messages);
    var notes = [];
    if (current.undated) notes.push(fmt(current.undated) + (current.undated === 1 ? ' message has' : ' messages have') + ' no date and ' + (current.undated === 1 ? 'was' : 'were') + ' left out.');
    if (current.unrecognised.length) notes.push('Not recognised and left out: ' + current.unrecognised.join(', ') + '.');
    notes.push('An export only holds chats that still exist, so deleted chats are not counted.');
    $('notes').textContent = notes.join(' ');
    say('Counted from 1 January ' + current.draft.meta.year + ' to ' + current.draft.meta.range_end + '.');
    result.hidden = false;
  }

  // ---------- building the story ----------
  var parts = null;
  function fetchText(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error('The story template could not be loaded. Reload the page and try again.'); return r.text(); });
  }
  function assets() {
    if (!parts) parts = Promise.all([fetchText(TEMPLATE), fetchText(CTA).then(JSON.parse).catch(function () { return null; })]);
    parts.catch(function () { parts = null; });
    return parts;
  }
  function story() {
    return assets().then(function (got) {
      if (got[0].indexOf(PLACEHOLDER) < 0) throw new Error('The story template is missing its data placeholder.');
      var data = JSON.parse(JSON.stringify(current.draft));
      data.meta.name = $('name').value.trim();
      data.made.features = data.made.features.map(function (f) { return { name: plain(f.name), count: f.count }; });
      if (got[1]) data.cta = got[1];
      var payload = JSON.stringify(data).replace(/<\//g, '<\\/');
      return got[0].split(PLACEHOLDER).join(payload);
    });
  }
  function url() {
    return story().then(function (html) {
      if (storyUrl) URL.revokeObjectURL(storyUrl);
      storyUrl = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
      return storyUrl;
    });
  }
  function download() {
    url().then(function (href) {
      var a = document.createElement('a');
      a.href = href; a.download = 'ai-wrapped-' + current.draft.meta.year + '.html';
      document.body.append(a); a.click(); a.remove();
    }).catch(function (err) { say(reason(err), true); });
  }

  // ---------- wiring ----------
  $('choose').addEventListener('click', function () { input.click(); });
  input.addEventListener('change', function () { take(input.files); });
  ['dragenter', 'dragover'].forEach(function (type) {
    pick.addEventListener(type, function (e) { e.preventDefault(); pick.classList.add('over'); });
  });
  ['dragleave', 'drop'].forEach(function (type) {
    pick.addEventListener(type, function (e) { e.preventDefault(); pick.classList.remove('over'); });
  });
  pick.addEventListener('drop', function (e) { take(e.dataTransfer && e.dataTransfer.files); });
  $('year').addEventListener('change', count);
  $('tz').addEventListener('change', count);
  $('open').addEventListener('click', function () {
    url().then(function (href) {
      $('frame').src = href;
      $('viewer').hidden = false; $('page').hidden = true;
      $('frame').focus();
    }).catch(function (err) { say(reason(err), true); });
  });
  $('download').addEventListener('click', download);
  $('save').addEventListener('click', download);
  $('back').addEventListener('click', function () {
    $('viewer').hidden = true; $('page').hidden = false; $('frame').src = 'about:blank';
    $('open').focus();
  });
})();
