import { stubResponse } from "./stubResponse.js";

export async function review(text) {
  try {
    const response = await fetch("/api/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!response.ok) throw new Error(`API returned ${response.status}`);
    return { data: await response.json(), sample: false };
  } catch (error) {
    // No API running: fall back to the bundled sample so the page still renders.
    return { data: stubResponse, sample: true, error: String(error) };
  }
}
