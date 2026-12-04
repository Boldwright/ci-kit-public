/* Vendored from Boldwright/n8n-platform engines/research-gate/citation_ledger.js @ 3b47b5e (PR #32).
   Change it there first, then copy it here: tests/test_research_figures.py runs the same cases on both sides. */
/* CITATION LEDGER BEGIN
   Source of truth: engines/research-gate/citation_ledger.js. tools/sync_research_gate_ledger.py copies this
   block into the Code nodes that use it; tests/test_research_gate_ledger.py fails if any copy drifts.

   Why (issues 28, 29, 30; runs 66796, 66813, 66831): whether a cited [n] exists and whether a figure is in
   evidence item n are facts, and only a model was checking them. The panel called real items phantom and
   HOLD three runs on it; the reviser then deleted sourced content; and figures not in any cited item passed.

   build(draft, items)        every [n] the draft cites, which are out of range, and every figure in a cited
                              sentence checked verbatim against the items that sentence cites.
   panelText(ledger, items)   the ledger as plain text for the panel and the reviser.
   contradicts(feedback, items)  true only when every "X is missing / [n] does not exist" claim in a seat's
                              feedback is disproved by the evidence. Unverifiable claims are never overridden. */
var CitationLedger = (function () {
  /* "[4]", "[7, 25, 26]", and the engine's labelled form "[3, 10, 22—GitHub Docs]" (ci-kit records 66559). */
  var MARKER = /\[(\d{1,3}(?:\s*,\s*\d{1,3})*)(?:\s*[—–;:-][^\]\n]{0,80})?\]/g;
  /* A figure: digits not glued to a word ("GPT-4", "top-3", "70B", "Qwen2.5"), optional decimals, optional
     % or x. A hyphen before the figure only counts as a range dash when a digit precedes it ("0.67-0.72").
     Issue numbers ("#2566") and anything inside a URL are identifiers, not figures. */
  var URL = /https?:\/\/\S+/g;
  var FIGURE = /(?<![A-Za-z_.\/\d#])(?<![A-Za-z]-)(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(\s?%|x|×)?(?!\.?\d)(?![A-Za-z])/g;
  var ABSENT = /\b(phantom|fabricat\w*|do(?:es)? not (?:exist|appear)|no such items?|appears? in no\b|not (?:in|found in|present in) (?:the |any )?evidence|nonexistent|non-existent|traces? to no)\b/i;

  function markersIn(text) {
    var out = [];
    String(text || '').replace(MARKER, function (m, list) {
      list.split(',').forEach(function (d) { var n = parseInt(d, 10); if (out.indexOf(n) === -1) out.push(n); });
      return m;
    });
    return out;
  }
  function figuresIn(text) {
    var out = [];
    String(text || '').replace(URL, ' ').replace(MARKER, ' ').replace(FIGURE, function (m, whole, dec, unit) {
      var raw = whole.replace(/,/g, '') + (dec || '');
      var v = parseFloat(raw);
      if (!dec && !unit && (v < 10 || (v >= 1900 && v <= 2099))) return m; /* small counts and years are not figures */
      out.push({ text: m.trim(), value: v });
      return m;
    });
    return out;
  }
  function valuesIn(text) { return figuresIn(text).map(function (f) { return f.value; }); }
  function hasValue(values, v) { return values.some(function (x) { return Math.abs(x - v) < 1e-9; }); }
  function sentences(text) {
    var units = [];
    String(text || '').split(/\n+/).forEach(function (line, li) {
      line.split(/(?<=[.!?;])\s+(?=[A-Z*"(\[])/).forEach(function (s) { if (s.trim()) units.push({ line: li, text: s.trim() }); });
    });
    return units;
  }
  function isRetrievalNote(item) {
    var src = String((item && item.source) || '').trim();
    var claim = String((item && item.claim) || '');
    return /^perplexity$/i.test(src) || /^(search result|retrieved)/i.test(src)
      || /^(the )?(retrieved|available)\b[^.]*\b(do|does|did) not\b/i.test(claim);
  }

  function build(draft, items) {
    items = items || [];
    var vals = items.map(function (e) { return valuesIn(e && e.claim); });
    var units = sentences(draft);
    var cited = markersIn(draft);
    var ledger = {
      markers_cited: cited,
      out_of_range: cited.filter(function (n) { return n < 1 || n > items.length; }),
      figures_checked: 0, figures_supported: 0, figures_uncited: 0, figures_unsupported: [],
      retrieval_notes_cited: cited.filter(function (n) { return n >= 1 && n <= items.length && isRetrievalNote(items[n - 1]); })
    };
    units.forEach(function (u, i) {
      var figs = figuresIn(u.text);
      if (!figs.length) return;
      /* a figure's citation is the sentence's own markers, else the next marked sentence on the same line,
         else the previous one ("reported 0.852 top-1. This beat the baselines [4].") */
      var refs = markersIn(u.text), j;
      for (j = i + 1; !refs.length && j < units.length && units[j].line === u.line; j++) refs = markersIn(units[j].text);
      for (j = i - 1; !refs.length && j >= 0 && units[j].line === u.line; j--) refs = markersIn(units[j].text);
      refs = refs.filter(function (n) { return n >= 1 && n <= items.length; });
      if (!refs.length) { ledger.figures_uncited += figs.length; return; }
      figs.forEach(function (f) {
        ledger.figures_checked++;
        if (refs.some(function (n) { return hasValue(vals[n - 1], f.value); })) ledger.figures_supported++;
        else ledger.figures_unsupported.push({ figure: f.text, cited: refs, sentence: u.text.slice(0, 240) });
      });
    });
    return ledger;
  }

  function panelText(ledger, items) {
    var inRange = ledger.markers_cited.filter(function (n) { return ledger.out_of_range.indexOf(n) === -1; }).sort(function (a, b) { return a - b; });
    var lines = ['CITATION LEDGER (computed in code from the evidence, not an opinion; do not contradict it):'];
    lines.push('- The evidence has ' + (items || []).length + ' items. These cited items EXIST: ' + (inRange.length ? '[' + inRange.join('], [') + ']' : 'none') + '. Never call one of them phantom, missing or nonexistent, even if it is not printed in the evidence above.');
    if (ledger.out_of_range.length) lines.push('- Cited but NOT in the evidence: [' + ledger.out_of_range.join('], [') + '].');
    lines.push('- Figures checked verbatim against the items their sentence cites: ' + ledger.figures_supported + ' of ' + ledger.figures_checked + ' found.');
    if (ledger.figures_unsupported.length) {
      lines.push('- Figures NOT found in any item their sentence cites:');
      ledger.figures_unsupported.slice(0, 12).forEach(function (u) { lines.push('  - ' + u.figure + ' (cites [' + u.cited.join('], [') + ']): "' + u.sentence.slice(0, 160) + '"'); });
    } else lines.push('- Every checked figure is in an item its sentence cites. A seat must not say such a figure is missing from its item.');
    if (ledger.retrieval_notes_cited.length) lines.push('- Cited items [' + ledger.retrieval_notes_cited.join('], [') + '] are notes written by the search step (absence or summary statements), not sources.');
    return lines.join('\n');
  }

  function contradicts(feedback, items) {
    items = items || [];
    var vals = items.map(function (e) { return valuesIn(e && e.claim); });
    var claims = sentences(feedback).filter(function (s) { return ABSENT.test(s.text); });
    if (!claims.length) return { contradicted: false, reason: '' };
    var reasons = [];
    for (var i = 0; i < claims.length; i++) {
      var s = claims[i].text, refs = markersIn(s);
      var named = (s.match(/\bitems?\s+(\d{1,3})(?:\s*(?:,|and|\/)\s*(\d{1,3}))?/gi) || []).join(' ').match(/\d{1,3}/g) || [];
      named.forEach(function (d) { var n = parseInt(d, 10); if (refs.indexOf(n) === -1) refs.push(n); });
      var figs = figuresIn(s.replace(/\bitems?\s+\d{1,3}(?:\s*(?:,|and|\/)\s*\d{1,3})?/gi, ' '));
      if (figs.length) {
        var pool = refs.filter(function (n) { return n >= 1 && n <= items.length; });
        var poolVals = pool.length ? pool.map(function (n) { return vals[n - 1]; }) : vals;
        var missing = figs.filter(function (f) { return !poolVals.some(function (v) { return hasValue(v, f.value); }); });
        if (missing.length) return { contradicted: false, reason: '' };
        reasons.push(figs.map(function (f) { return f.text; }).join(', ') + ' is in ' + (pool.length ? 'item [' + pool.join('], [') + ']' : 'the evidence'));
      } else if (refs.length) {
        if (refs.some(function (n) { return n < 1 || n > items.length; })) return { contradicted: false, reason: '' };
        reasons.push('[' + refs.join('], [') + '] exist' + (refs.length === 1 ? 's' : '') + ' in the evidence');
      } else {
        return { contradicted: false, reason: '' }; /* names nothing checkable: leave it to the panel */
      }
    }
    return { contradicted: true, reason: 'Disproved by the citation ledger: ' + reasons.join('; ') + '.' };
  }

  return { build: build, panelText: panelText, contradicts: contradicts, figuresIn: figuresIn, markersIn: markersIn, isRetrievalNote: isRetrievalNote };
})();
/* CITATION LEDGER END */
if (typeof module !== 'undefined' && module.exports) module.exports = CitationLedger;
