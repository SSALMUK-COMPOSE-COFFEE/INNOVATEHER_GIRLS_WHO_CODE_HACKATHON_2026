import { useState, type ComponentPropsWithoutRef } from "react";
import { completeDate } from "../format";

export function DateInput({
  type,
  value,
  onCommit,
  ...rest
}: {
  type: "date" | "datetime-local";
  value: string;
  onCommit: (value: string) => void;
} & Omit<ComponentPropsWithoutRef<"input">, "type" | "value" | "max" | "onChange" | "onBlur">) {
  const [draft, setDraft] = useState(value);
  const [seen, setSeen] = useState(value);

  if (value !== seen) {
    setSeen(value);
    setDraft(value);
  }

  return (
    <input
      {...rest}
      type={type}
      value={draft}
      max={type === "date" ? "9999-12-31" : "9999-12-31T23:59"}
      onChange={(event) => {
        const next = event.target.value;
        setDraft(next);
        if (next ? completeDate(next) : !event.target.validity.badInput) onCommit(next);
      }}
      onBlur={(event) => {
        if (completeDate(draft)) return;
        setDraft(value);
        if (value && !event.target.value && !event.target.validity.badInput) onCommit("");
      }}
    />
  );
}
