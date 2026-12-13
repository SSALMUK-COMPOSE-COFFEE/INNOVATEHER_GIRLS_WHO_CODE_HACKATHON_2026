import type { Category, Recipient } from "./types";

export const DISCLAIMER =
  "Receipts is not legal advice. Keep your original screenshots and, where possible, export the original conversation from the platform.";

export function categoryLabel(category: Category): string {
  switch (category) {
    case "insult":
      return "Insult";
    case "threat":
      return "Threat";
    case "stalking":
      return "Stalking";
    case "unwanted_contact":
      return "Unwanted contact";
    case "none":
      return "None";
  }
}

export function recipientLabel(recipient: Recipient): string {
  switch (recipient) {
    case "platform":
      return "Platform report";
    case "school_work":
      return "School / workplace";
    case "police":
      return "Police summary";
  }
}

export function chipLabel(category: string): string {
  if (
    category === "insult" ||
    category === "threat" ||
    category === "stalking" ||
    category === "unwanted_contact" ||
    category === "none"
  ) {
    return categoryLabel(category);
  }
  return category;
}
