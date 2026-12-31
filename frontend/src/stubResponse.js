// Sample response, used only when the API is not running, so the page still
// renders. It is labelled "sample data" in the UI when this path is taken.
export const stubResponse = {
  confirmed: [
    {
      point: "The client said: It should have five pages, one of them a gallery.",
      quote: "It should have five pages, one of them a gallery.",
    },
    {
      point: "The client said: We want it live before Diwali.",
      quote: "We want it live before Diwali.",
    },
  ],
  unclear: [
    {
      point: "The client wants a modern, professional design.",
      reason:
        "The quote is not in the pasted text word for word (paraphrased or invented).",
      quote: "The client wants a modern professional design.",
    },
    {
      point: "Make it look modern and professional.",
      reason: "No measurable criterion in the sentence, so it cannot be built or checked.",
      quote: "",
    },
  ],
  missing: [
    {
      item: "definition of done",
      question: "What has to be true for you to call this finished?",
    },
    { item: "budget", question: "What is the budget, and how are payments split?" },
  ],
  brief_title: "Project brief (draft, editable)",
  brief_sections: [
    { heading: "Scope", body: "Five page site, one page is a gallery." },
    { heading: "Deadline", body: "Live before Diwali (date not fixed)." },
    { heading: "Still open", body: "What finished means, budget." },
  ],
  deliverables: [
    { item: "Five page site", status: "confirmed" },
    { item: "Gallery page", status: "confirmed" },
    { item: "To be decided: budget", status: "unconfirmed" },
  ],
  questions: [
    "What has to be true for you to call this finished?",
    "What is the budget, and how are payments split?",
  ],
  meta: { extractor: "sample", quote_rule: "", claims_seen: 4, claims_rejected: 2 },
};
