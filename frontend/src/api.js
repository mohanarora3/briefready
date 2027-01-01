// The review call. If the API is down the page says so and offers a retry: it
// never shows sample data as if it came from the text the user pasted.

export async function review(text, { signal } = {}) {
  const response = await fetch("/api/review", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
    signal,
  });
  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new Error(
      `The review service answered ${response.status}. ${detail.slice(0, 200)}`.trim()
    );
  }
  return response.json();
}

// Compare a later request with the message the brief was built from.
export async function compareScope(original, request, { signal } = {}) {
  const response = await fetch("/api/scope", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ original, request }),
    signal,
  });
  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new Error(`The comparison answered ${response.status}. ${detail.slice(0, 200)}`.trim());
  }
  return response.json();
}

// Fold the client's replies back into the brief.
export async function foldAnswers(text, answers, { signal } = {}) {
  const response = await fetch("/api/answers", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, answers }),
    signal,
  });
  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new Error(`The answer check answered ${response.status}. ${detail.slice(0, 200)}`.trim());
  }
  return response.json();
}
