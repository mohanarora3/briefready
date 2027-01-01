// Assembling the brief and the question list into text the user can send.

export function briefMarkdown({ title, sections, questions, source, meta }) {
  const lines = [`# ${title || "Project brief"}`, ""];
  for (const section of sections) {
    lines.push(`## ${section.heading}`, "", section.body.trim() || "_Nothing yet._", "");
  }
  if (questions.length) {
    lines.push("## Questions to send the client", "");
    questions.forEach((question, index) => lines.push(`${index + 1}. ${question}`));
    lines.push("");
  }
  lines.push("---", "");
  lines.push(
    meta
      ? `Every confirmed line is a quote from the client's message, checked word for word. ${meta.claims_seen} claims checked, ${meta.claims_rejected} rejected.`
      : "Every confirmed line is a quote from the client's message, checked word for word."
  );
  if (source) {
    lines.push("", "### The message this was built from", "", "> " + source.replace(/\n+/g, "\n> "));
  }
  return lines.join("\n");
}

export function sectionsToText(sections) {
  return sections
    .map((section) => `${section.heading}\n${section.body.trim()}`)
    .join("\n\n");
}

export function questionsToText(questions) {
  return questions
    .map((question, index) => {
      if (typeof question === "string") return `${index + 1}. ${question}`;
      return `${index + 1}. [${question.priority.toUpperCase()}] ${question.question}`;
    })
    .join("\n");
}

export function downloadText(filename, text) {
  const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
