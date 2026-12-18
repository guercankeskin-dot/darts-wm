/* Liest Spielplan, Ergebnisse, Setzliste und Turnierbaum aus dem Wikitext des
   Wikipedia-Artikels "2027 PDC World Darts Championship" (CC BY-SA 4.0).
   Gleiche Logik wie update.py, damit die App die Daten direkt im Browser holen kann. */
(function (root) {
  const MONTHS = {January:1,February:2,March:3,April:4,May:5,June:6,July:7,August:8,September:9,October:10,November:11,December:12};
  const ROUNDS = {'1':'1. Runde','2':'2. Runde','3':'3. Runde','4':'Achtelfinale','QF':'Viertelfinale','SF':'Halbfinale','F':'Finale'};
  const ATTR = /^\s*((rowspan|colspan|style|scope|class)\s*=\s*("[^"]*"|\S+)\s*)+$/;

  function splitCells(line) {
    const s = line.slice(1), cells = [];
    let cur = '', depth = 0, i = 0;
    while (i < s.length) {
      const two = s.slice(i, i + 2);
      if (two === '{{' || two === '[[') { depth++; cur += two; i += 2; continue; }
      if (two === '}}' || two === ']]') { depth = Math.max(0, depth - 1); cur += two; i += 2; continue; }
      if (two === '||' && depth === 0) { cells.push(cur); cur = ''; i += 2; continue; }
      cur += s[i]; i++;
    }
    cells.push(cur);
    return cells.map(c => {
      let d = 0, cut = -1;
      for (let j = 0; j < c.length; j++) {
        const t = c.slice(j, j + 2);
        if (t === '{{' || t === '[[') d++;
        else if (t === '}}' || t === ']]') d--;
        else if (c[j] === '|' && d === 0) { cut = j; break; }
      }
      if (cut >= 0 && ATTR.test(c.slice(0, cut))) c = c.slice(cut + 1);
      return c.trim();
    });
  }

  function clean(t) {
    t = t.replace(/<ref[^>]*\/>|<ref[\s\S]*?<\/ref>/g, '');
    t = t.replace(/\[\[(?:[^|\]]*\|)?([^\]]*)\]\]/g, '$1');
    t = t.replace(/\{\{(?:flagathlete|flagicon)[^}]*\}\}/g, '');
    t = t.replace(/\{\{[^{}]*\}\}/g, '');
    t = t.replace(/<[^>]+>/g, '').replace(/&nbsp;/g, ' ');
    return t.replace(/\s+/g, ' ').trim();
  }

  function player(cell) {
    // Neues Format: {{PDCFlag|Name|avg=96.96|b=1}}, b markiert den Sieger
    const f = cell.match(/\{\{\s*PDCFlag\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}/i);
    if (f) {
      const parts = f[1].split(/\|(?![^\[]*\]\])/), kv = {};
      parts.slice(1).forEach(x => { const i = x.indexOf('='); if (i > 0) kv[x.slice(0, i).trim()] = x.slice(i + 1).trim(); });
      const a = parseFloat(kv.avg);
      const won = !!(kv.b && kv.b !== '0') || cell.includes("'''");
      return [clean(parts[0].replace(/'''/g, '')), isNaN(a) ? null : a, won];
    }
    const won = cell.includes("'''");
    const bare = cell.replace(/\{\{[^{}]*\}\}|<[^>]+>/g, ' ').trim();
    const m = bare.match(/(\d{2,3}\.\d{1,2})\s*\)?\s*$/);
    let name = clean(cell.replace(/'''/g, ''));
    name = name.replace(/\(?\s*\d{2,3}\.\d{1,2}\s*\)?$/, '').trim();
    return [name, m ? parseFloat(m[1]) : null, won];
  }

  function score(cell) {
    let m = cell.match(/dart score\s*\|\s*(\d+)\s*\|\s*(\d+)/);
    if (!m) m = clean(cell).match(/^\s*(\d+)\s*[–\-:]\s*(\d+)\s*$/);
    return m ? [parseInt(m[1], 10), parseInt(m[2], 10)] : null;
  }

  function parse(text) {
    const a = text.indexOf('==Schedule=='), b = text.indexOf('==Draw==');
    if (a < 0 || b < 0) throw new Error('Abschnitte nicht gefunden');
    const matches = [];
    let date = null, time = null, rnd = null;
    const y0 = (text.match(/dates\s*=\s*\d+ \w+ (\d{4})/) || [])[1];   // Startjahr, falls im Spielplan kein Jahr steht
    for (const line of text.slice(a, b).split('\n')) {
      const d = line.match(/title=\w+day, (\d+) (\w+)(?: (\d{4}))?/);
      if (d && MONTHS[d[2]]) {
        const y = d[3] || (y0 ? (MONTHS[d[2]] >= 7 ? +y0 : +y0 + 1) : '');
        date = `${y}-${String(MONTHS[d[2]]).padStart(2, '0')}-${String(+d[1]).padStart(2, '0')}`;
      }
      const t = line.match(/(Afternoon|Evening|Morning) session \((\d+:\d+) (?:\[\[[^\]]*\|)?GMT/);
      if (t) time = t[2];
      if (!/^\|\s*('''\d+'''|\d+)\s*\|\|/.test(line)) continue;
      let c = splitCells(line);
      const no = parseInt(clean(c[0].replace(/'''/g, '')), 10);
      if (ROUNDS[clean(c[1])] !== undefined) { rnd = clean(c[1]); c = [c[0]].concat(c.slice(2)); }
      if (c.length < 4) continue;
      const [p1, a1, w1] = player(c[1]), sc = score(c[2]), [p2, a2, w2] = player(c[3]);
      const sets = c.slice(4).map(score).filter(Boolean);
      matches.push({no, date, time, round: rnd, roundName: ROUNDS[rnd] || rnd, p1, p2, avg1: a1, avg2: a2,
        s1: sc ? sc[0] : null, s2: sc ? sc[1] : null, sets,
        winner: w1 && !w2 ? 1 : w2 && !w1 ? 2 : null});
    }
    const seeds = {};
    for (const m of text.matchAll(/RD1-seed(\d+)\s*=\s*([^\n|]*)\n\|\s*RD1-team\1\s*=\s*(.*)/g)) {
      const sd = m[2].trim(), n = m[3].match(/PDCFlag\|(?:txt=)?([^|}]+)/) || m[3].match(/txt=([^|}]+)/);
      if (n && sd && sd !== '&nbsp;') seeds[clean(n[1])] = sd;
    }
    const draw = [];
    for (const block of text.slice(b).split('{{#invoke:bracket|16TeamBracket').slice(1)) {
      for (let i = 1; i <= 16; i++) {
        const k = String(i).padStart(2, '0');
        const m = block.match(new RegExp('RD1-team' + k + '\\s*=\\s*(.*?)\\s*(?=\\|\\s*RD1-|\\n|$)'));
        const t = m ? m[1] : '', n = t.match(/PDCFlag\|(?:txt=)?([^|}]+)/);
        draw.push(n ? clean(n[1]) : clean(t));
      }
    }
    if (matches.length < 120) throw new Error('nur ' + matches.length + ' Spiele gefunden');
    return {matches, seeds, draw};
  }

  const api = {parse, clean, splitCells};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.WikiParse = api;
})(this);
