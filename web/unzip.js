/* Reads the JSON files inside a .zip in the browser, with no libraries.

   Only the files that are needed are read from disk, so a large export is not loaded whole.
   Uses the browser's own DecompressionStream to inflate. Makes no network requests. */
(function (root) {
  'use strict';

  function u16(v, o) { return v.getUint16(o, true); }
  function u32(v, o) { return v.getUint32(o, true); }
  function u64(v, o) { return u32(v, o) + u32(v, o + 4) * 4294967296; }
  function view(blob) { return blob.arrayBuffer().then(function (b) { return new DataView(b); }); }

  /* Returns the list of entries in the zip: { name, method, size, packed, offset }. */
  function entries(file) {
    var tail = Math.min(file.size, 65557 + 20);
    return view(file.slice(file.size - tail)).then(function (v) {
      var at = -1;
      for (var i = v.byteLength - 22; i >= 0; i--) if (u32(v, i) === 0x06054b50) { at = i; break; }
      if (at < 0) throw new Error('This file is not a zip, or it is damaged.');
      var count = u16(v, at + 10), length = u32(v, at + 12), start = u32(v, at + 16);
      if (count === 0xffff || length === 0xffffffff || start === 0xffffffff) {
        // Zip64, used for very large archives: the real figures sit in a second record.
        var loc = at - 20;
        if (loc < 0 || u32(v, loc) !== 0x07064b50) throw new Error('This zip is too large for this page to read.');
        var recordAt = u64(v, loc + 8);
        return view(file.slice(recordAt, recordAt + 56)).then(function (r) {
          if (u32(r, 0) !== 0x06064b50) throw new Error('This zip is too large for this page to read.');
          return directory(file, u64(r, 32), u64(r, 40), u64(r, 48));
        });
      }
      return directory(file, count, length, start);
    });
  }

  function directory(file, count, length, start) {
    return view(file.slice(start, start + length)).then(function (v) {
      var list = [], o = 0, decoder = new TextDecoder('utf-8');
      for (var n = 0; n < count && o + 46 <= v.byteLength; n++) {
        if (u32(v, o) !== 0x02014b50) break;
        var method = u16(v, o + 10), packed = u32(v, o + 20), size = u32(v, o + 24);
        var nameLength = u16(v, o + 28), extraLength = u16(v, o + 30), commentLength = u16(v, o + 32), offset = u32(v, o + 42);
        var name = decoder.decode(new Uint8Array(v.buffer, v.byteOffset + o + 46, nameLength));
        // Zip64 sizes and offsets are carried in an extra field.
        var e = o + 46 + nameLength, end = e + extraLength;
        while (e + 4 <= end) {
          var id = u16(v, e), len = u16(v, e + 2), p = e + 4;
          if (id === 1) {
            if (size === 0xffffffff) { size = u64(v, p); p += 8; }
            if (packed === 0xffffffff) { packed = u64(v, p); p += 8; }
            if (offset === 0xffffffff) { offset = u64(v, p); p += 8; }
          }
          e += 4 + len;
        }
        list.push({ name: name, method: method, size: size, packed: packed, offset: offset });
        o += 46 + nameLength + extraLength + commentLength;
      }
      return list;
    });
  }

  /* Returns the text of one entry. */
  function text(file, entry) {
    return view(file.slice(entry.offset, entry.offset + 30)).then(function (v) {
      if (u32(v, 0) !== 0x04034b50) throw new Error('This zip is damaged.');
      var from = entry.offset + 30 + u16(v, 26) + u16(v, 28), body = file.slice(from, from + entry.packed);
      if (entry.method === 0) return body.text();
      if (entry.method !== 8) throw new Error('This zip uses a kind of compression this page cannot read.');
      if (typeof DecompressionStream !== 'function') throw new Error('This browser cannot open zip files. Unzip the export and choose the .json files instead.');
      return new Response(body.stream().pipeThrough(new DecompressionStream('deflate-raw'))).text();
    });
  }

  /* Returns [{ name, data }] for every JSON file in the zip that parses, in name order. */
  function jsonFiles(file, wanted) {
    return entries(file).then(function (list) {
      var picked = list.filter(function (e) { return /\.json$/i.test(e.name) && (!wanted || wanted(e)); })
        .sort(function (a, b) { return a.name < b.name ? -1 : a.name > b.name ? 1 : 0; });
      var out = [];
      return picked.reduce(function (chain, entry) {
        return chain.then(function () { return text(file, entry); }).then(function (t) {
          try { out.push({ name: entry.name, data: JSON.parse(t) }); } catch (err) { /* not JSON after all: skip it */ }
        });
      }, Promise.resolve()).then(function () { return out; });
    });
  }

  root.AIWrappedZip = { entries: entries, text: text, jsonFiles: jsonFiles };
})(typeof self !== 'undefined' ? self : this);
