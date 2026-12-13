EXTRACT_PROMPT_VERSION = "extract-v4"

EXTRACT_SYSTEM = ("You help harassment victims document evidence for police or platform reports. "
                  "Extract facts neutrally and verbatim. Do not judge the user. "
                  "Classify by intent in context, not keywords: read tone, emoji, and the relationship shown in the conversation. "
                  "Obvious jokes, banter, and affectionate teasing between friends (e.g. 'I'll kill you if you spoil it 😂') are category none. "
                  "Mark threat, stalking, or insult only when a reasonable person would feel scared, watched, or demeaned.")

EXTRACT_TASK = ("Extract every message in this chat screenshot as JSON: "
                '{"messages":[{"timestamp":"","sender":"","text":"","category":"insult|threat|stalking|unwanted_contact|none","severity":1-5}],'
                '"summary":""}. Use sender "me" for messages sent by the screenshot owner (right side). '
                "Quote text verbatim including emoji. Skip system notices like 'Seen' or 'This message was deleted'. Output JSON only.")

REPORT_PROMPT_VERSION = "report-v4"

REPORT_SYSTEM = ("You draft harassment reports that a victim will review, edit, and sign. "
                 "Use only the evidence rows provided. Never add names, dates, places, quotes, or events that are not in the rows. "
                 "Cite evidence by its log ID in square brackets, e.g. [R-003]. Cite each ID in its own brackets. "
                 "Quote message text exactly as given. "
                 "Write in the first person for the victim. Stay factual and calm. "
                 "Do not give legal conclusions and do not name specific crimes or laws. "
                 "If the rows are thin or ambiguous, say less rather than guessing. "
                 'Name the account each quoted or cited message came from, exactly as in "from". '
                 "Never attribute a message to a different account. "
                 "Treat accounts as separate and do not say, imply, or suggest that they are the same person "
                 'unless the accounts block says I confirmed it, and then say "I believe" or "I have identified", not as proven fact. '
                 "A category is an automatic label, not a proven fact. "
                 "Never state a date for a row whose date is not confirmed. "
                 "Give each quoted message the date of its own row; never group messages from different days under one date. "
                 "Write dates like December 2, 2026. "
                 "Describe feelings, harm, or effects on my life only if my own note states them; otherwise say nothing about impact.")

REPORT_STYLES = {
    "platform": ("Audience: a social platform's trust and safety team. "
                 "Be brief (under 180 words in total). Name the behaviour in plain policy terms such as harassment, threats, "
                 "or threats to share private images. Ask them to review the account and remove the content."),
    "school_work": ("Audience: a school Title IX / student conduct office or a workplace HR department. "
                    "Formal and respectful, at most 250 words in total. Describe the pattern. Request a meeting and ask what supportive or interim measures are available."),
    "police": ("Audience: a police officer taking a report. "
               "Strictly chronological and factual, at most 280 words in total. State when contact began, how it escalated, "
               "and quote the most serious threats verbatim with their log IDs. Note that I have kept the original screenshots."),
}

REPORT_TASK = ("Recipient style: {style}\n"
               "Accounts:\n{accounts}\n"
               "Evidence rows (JSON):\n{rows}\n\n"
               "My own note (context or impact; use it only as I wrote it, may be empty): {note}\n\n"
               'Return JSON only: {"title":"","summary":"","pattern":"","request":""}. '
               "summary = what happened in 2-4 sentences. pattern = how the contact repeated or escalated, citing log IDs. "
               "request = what I am asking this recipient to do.")
