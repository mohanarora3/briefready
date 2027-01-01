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
