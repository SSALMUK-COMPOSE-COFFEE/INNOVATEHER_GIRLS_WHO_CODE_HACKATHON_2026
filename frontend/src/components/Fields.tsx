import { useId } from "react";
import { CATEGORIES, asCategory, asSeverity, type Category } from "../types";
import { categoryLabel } from "../copy";

export function CategorySelect({
  value,
  label,
  onChange,
}: {
  value: Category;
  label: string;
  onChange: (value: Category) => void;
}) {
  return (
    <select className="category-select" aria-label={label} value={value} onChange={(event) => onChange(asCategory(event.target.value))}>
      {CATEGORIES.map((category) => (
        <option key={category} value={category}>
          {categoryLabel(category)}
        </option>
      ))}
    </select>
  );
}

export function ScreenshotDateField({
  value,
  onChange,
  wide = false,
}: {
  value: string;
  onChange: (value: string) => void;
  wide?: boolean;
}) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={wide ? "field field-wide" : "field"}>
      <label htmlFor={id}>Screenshot taken on</label>
      <input
        id={id}
        type="date"
        value={value}
        aria-describedby={hintId}
        onChange={(event) => onChange(event.target.value)}
      />
      <p id={hintId} className="quiet">
        Helps turn 'Today' and 'Yesterday' into real dates.
      </p>
    </div>
  );
}

export function SeveritySelect({
  value,
  label,
  onChange,
}: {
  value: number;
  label: string;
  onChange: (value: number) => void;
}) {
  return (
    <select aria-label={label} value={value} onChange={(event) => onChange(asSeverity(event.target.value))}>
      {[1, 2, 3, 4, 5].map((level) => (
        <option key={level} value={level}>
          {level}
        </option>
      ))}
    </select>
  );
}
