// RFC 4180 reading for the upload page: quoted fields, doubled quotes, CRLF or LF. It only
// splits text into cells; every number stays the engine's string.

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"') {
        if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false;
      } else cell += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") { row.push(cell); cell = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); rows.push(row); row = []; cell = "";
    } else cell += ch;
  }
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  // Python's csv.DictReader skips blank lines; so does this
  return rows.filter((r) => !(r.length === 1 && r[0] === ""));
}

/** Header cells and the number of data rows, as `bondengine price` will count them. */
export function describeCsv(text: string): { header: string[]; rows: number } {
  const all = parseCsv(text);
  return { header: (all[0] ?? []).map((h) => h.trim()), rows: Math.max(0, all.length - 1) };
}
