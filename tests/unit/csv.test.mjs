// Unit tests for web/js/lib/csv.js (run with: npm run test:unit)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { csvCell, toCsv } from '../../web/js/lib/csv.js';

test('quotes values and escapes embedded quotes', () => {
  assert.equal(csvCell('He said "hi"'), '"He said ""hi"""');
});

test('null and undefined become empty cells', () => {
  assert.equal(csvCell(null), '""');
  assert.equal(csvCell(undefined), '""');
});

test('numbers are serialised as text', () => {
  assert.equal(csvCell(10), '"10"');
});

test('rows are joined with CRLF', () => {
  assert.equal(toCsv([['a', 'b'], ['c', 'd']]), '"a","b"\r\n"c","d"');
});

// DEF-12: spreadsheet formula injection. Leading =, +, -, @, tab and carriage return must be neutralised.
for (const payload of ['=HYPERLINK("http://example.test","x")', '+1+1', '-2+3', '@SUM(A1)', '\t=1', '\r=1']) {
  test(`neutralises formula payload ${JSON.stringify(payload)}`, () => {
    assert.ok(csvCell(payload).startsWith(`"'`), csvCell(payload));
  });
}

test('ordinary text and negative-looking hospital names that are not formulas keep their content', () => {
  assert.equal(csvCell('Mayo Hospital'), '"Mayo Hospital"');
  assert.equal(csvCell("'=quoted"), `"'=quoted"`);
});
