/* Does n8n accept each expression? Asks n8n's own expression code, never a copy of it (ci-kit #16).

   stdin:  a JSON array of parameter values the caller treats as expressions (in n8n, strings that start with "=").
   stdout: a JSON array of the same length: null when n8n compiles the value, else
           {message, n8n, at, open, close, cut} with offsets into the value as given (the "=" is offset 0).

   The verdict is n8n's. Production n8n 2.31.5 runs n8n-workflow 2.31.3, whose Expression.resolveSimpleParameterValue
   (dist/cjs/expression.js) strips the "=", refuses `.constructor`, and hands the rest to @n8n/tournament 1.7.1
   (pinned in package.json and package-lock.json next to this file). Tournament's FunctionEvaluator.getFunction splits
   the text into {{ }} segments (ExpressionSplitter.splitExpression: a segment ends at the FIRST unescaped "}}", even
   inside a string or object literal), parses each segment with esprima-next (Parser.parseWithEsprimaNext), builds the
   function body and compiles it with `new Function`. A SyntaxError anywhere there is what n8n reports as
   "invalid syntax". This script calls getFunction and never calls the function it returns: no expression is run.

   Only the position is worked out here: the first segment esprima-next refuses, the offset it names, and whether
   n8n closed that segment at a "}}" that the rest of the value continues past (the PR #58 break). */
'use strict';

// Resolved from this directory's node_modules (npm ci from the lockfile next to this file).
const { Tournament } = require('@n8n/tournament');
const { FunctionEvaluator } = require('@n8n/tournament/dist/FunctionEvaluator.js');
const { splitExpression } = require('@n8n/tournament/dist/ExpressionSplitter.js');
const esprima = require('esprima-next');

// n8n-workflow 2.31.3 dist/cjs/expression.js, resolveSimpleParameterValue: thrown before any parsing.
const CONSTRUCTOR = /\.\s*constructor/gm;

const evaluator = new FunctionEvaluator(new Tournament(() => {}));

/* Where each {{ }} segment sits in the text: the same walk as splitExpression in @n8n/tournament 1.7.1
   (dist/ExpressionSplitter.js), keeping offsets. Used for positions only; it is checked against n8n's own
   chunks below and dropped when they disagree. */
function segments(expr) {
  const out = [];
  let i = 0;
  let open = -1;
  for (;;) {
    const want = open < 0 ? '{{' : '}}';
    let j = expr.indexOf(want, i);
    while (j >= 0) {
      let k = j;
      while (k > 0 && expr[k - 1] === '\\') k -= 1;
      if ((j - k) % 2 === 0) break;   // an even run of backslashes before it: not escaped
      j = expr.indexOf(want, j + 2);
    }
    if (j < 0) {
      if (open >= 0) out.push({ start: open + 2, end: expr.length, closed: false });
      return out;
    }
    if (open < 0) open = j;
    else { out.push({ start: open + 2, end: j, closed: true }); open = -1; }
    i = j + 2;
  }
}

function esprimaError(code) {
  // The options n8n uses (tournament dist/Parser.js parseWithEsprimaNext, with recast's defaults).
  try {
    esprima.parse(code, { loc: true, range: false, tolerant: true, tokens: true, comment: true, jsx: false, sourceType: 'module' });
    return null;
  } catch (e) {
    return e;
  }
}

function locate(expr, message) {
  const chunks = splitExpression(expr).filter((c) => c.type === 'code');
  const segs = segments(expr);
  const sameShape = segs.length === chunks.length;
  for (let n = 0; n < chunks.length; n += 1) {
    const text = chunks[n].text;
    const wrapped = text.trimStart()[0] === '{';   // tournament's maybeWrapExpr
    const err = esprimaError(wrapped ? '(' + text + ')' : text);
    let failed = err;
    if (!failed) {
      try { evaluator.getFunction('{{' + text + '}}'); } catch (e) { failed = e; }
    }
    if (!failed) continue;
    const seg = sameShape ? segs[n] : null;
    const inner = err && typeof err.index === 'number' ? Math.max(0, err.index - (wrapped ? 1 : 0)) : 0;
    const res = {
      message: (err && (err.description || err.message)) || failed.message || String(failed),
      n8n: 'invalid syntax',
      at: seg ? 1 + seg.start + Math.min(inner, seg.end - seg.start) : null,
      open: seg ? 1 + seg.start - 2 : null,
      close: seg && seg.closed ? 1 + seg.end : null,
      cut: false,
    };
    // Closed at a "}}" and the text after it holds another "}}": n8n ended the expression early, the PR #58 case.
    if (seg && seg.closed) {
      const closes = new Set(segs.filter((s) => s.closed).map((s) => s.end));
      for (let j = expr.indexOf('}}', seg.end + 2); j >= 0; j = expr.indexOf('}}', j + 1)) {
        if (!closes.has(j) && !segs.some((s) => j >= s.start && j < s.end)) { res.cut = true; break; }
      }
    }
    return res;
  }
  return { message, n8n: message, at: null, open: null, close: null, cut: false };
}

function check(value) {
  // Which values are expressions is the caller's choice (check_n8n_expressions.py: strings that start with "=").
  if (typeof value !== 'string') return null;
  const expr = value[0] === '=' ? value.slice(1) : value;
  if (!expr) return null;   // Tournament.execute returns an empty expression as it is
  CONSTRUCTOR.lastIndex = 0;
  const m = CONSTRUCTOR.exec(expr);
  if (m) {
    return { message: 'n8n refuses any expression containing `.constructor`', n8n: 'Expression contains invalid constructor function call',
      at: 1 + m.index, open: null, close: null, cut: false };
  }
  try {
    evaluator.getFunction(expr);
    return null;
  } catch (e) {
    return locate(expr, (e && e.message) || String(e));
  }
}

let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (d) => { input += d; });
process.stdin.on('end', () => {
  const values = JSON.parse(input || '[]');
  process.stdout.write(JSON.stringify(values.map(check)));
});
