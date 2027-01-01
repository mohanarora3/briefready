// Turn the pasted text plus the spans the API returned into renderable
// segments, so a highlight lands on the exact characters the gate verified.

export function buildSegments(text, marks) {
  const source = text || "";
  const sorted = (marks || [])
    .filter((mark) => Number.isInteger(mark.start) && Number.isInteger(mark.end))
    .filter((mark) => mark.start >= 0 && mark.end > mark.start && mark.start < source.length)
    .sort((a, b) => a.start - b.start);

  const segments = [];
  let cursor = 0;
  for (const mark of sorted) {
    const start = Math.max(mark.start, cursor);
    const end = Math.min(mark.end, source.length);
    if (start > cursor) segments.push({ text: source.slice(cursor, start), mark: null });
    if (end > start) segments.push({ text: source.slice(start, end), mark });
    cursor = Math.max(cursor, end);
  }
  if (cursor < source.length) segments.push({ text: source.slice(cursor), mark: null });
  return segments;
}

export function lineOf(text, index) {
  if (!Number.isInteger(index) || index < 0) return null;
  return (text || "").slice(0, index).split("\n").length;
}
