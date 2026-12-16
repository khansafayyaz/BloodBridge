/* CSV serialisation used by the admin request report. Pure functions (no DOM), unit-tested in tests/unit. */

// Spreadsheet applications evaluate cells that start with these characters as formulas (DEF-12).
const FORMULA_PREFIX = /^[=+\-@\t\r]/;

export function neutraliseFormula(text) {
  return FORMULA_PREFIX.test(text) ? `'${text}` : text;
}

export function csvCell(value) {
  const text = neutraliseFormula(String(value ?? ''));
  return `"${text.replace(/"/g, '""')}"`;
}

export function toCsv(rows) {
  return rows.map(row => row.map(csvCell).join(',')).join('\r\n');
}
