import { useCallback, useEffect, useRef, useState } from "react";

// Copy to clipboard with a short confirmation. Falls back to a hidden textarea
// when the async clipboard API is unavailable (older browsers, plain http).
export function useCopy() {
  const [copied, setCopied] = useState("");
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = useCallback(async (label, value) => {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(value);
      } else {
        const area = document.createElement("textarea");
        area.value = value;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        area.remove();
      }
      setCopied(label);
    } catch {
      setCopied("");
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopied(""), 1900);
  }, []);

  return { copied, copy };
}
