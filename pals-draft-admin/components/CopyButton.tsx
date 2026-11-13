"use client";

import { Check, Copy, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";

interface CopyButtonProps {
  label: string;
  value: string;
}

export function CopyButton({ label, value }: CopyButtonProps) {
  const [state, setState] = useState<"idle" | "success" | "error">("idle");

  useEffect(() => {
    if (state === "idle") return;
    const timeout = window.setTimeout(() => setState("idle"), 2_500);
    return () => window.clearTimeout(timeout);
  }, [state]);

  async function copyValue() {
    try {
      if (
        typeof navigator === "undefined" ||
        typeof navigator.clipboard?.writeText !== "function"
      ) {
        throw new Error("Clipboard API unavailable");
      }
      await navigator.clipboard.writeText(value);
      setState("success");
    } catch {
      setState("error");
    }
  }

  const buttonLabel =
    state === "success"
      ? `${label} copied`
      : state === "error"
        ? `Retry copying ${label}`
        : `Copy ${label}`;
  const announcement =
    state === "success"
      ? `${label} copied to clipboard.`
      : state === "error"
        ? `${label} could not be copied. Clipboard access may be unavailable.`
        : "";

  return (
    <>
      <button
        className="iconButton"
        data-copy-state={state}
        type="button"
        onClick={copyValue}
        aria-label={buttonLabel}
        title={buttonLabel}
      >
        {state === "success" ? (
          <Check aria-hidden="true" size={15} />
        ) : state === "error" ? (
          <TriangleAlert aria-hidden="true" size={15} />
        ) : (
          <Copy aria-hidden="true" size={15} />
        )}
      </button>
      <span className="srOnly" role="status" aria-live="polite" aria-atomic="true">
        {announcement}
      </span>
    </>
  );
}
