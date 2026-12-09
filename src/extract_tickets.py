"""Extract all open tickets to individual markdown files for AI analysis."""

import os
import re
import sys
from typing import Any

from cw_settings import connect
from cwpsa_api.exceptions import ConnectWiseError

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "tickets")


def sanitize_filename(text: str) -> str:
    """Convert text to a safe filename fragment."""
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s]+", "_", text.strip())
    return text[:80]


def field(obj: dict, *keys: str) -> str:
    """Safely extract a nested field value as a string."""
    val: Any = obj
    for k in keys:
        if isinstance(val, dict):
            val = val.get(k)
        else:
            return ""
    return str(val) if val is not None else ""


def ticket_to_markdown(ticket: dict, notes: list[dict]) -> str:
    """Render a ticket and its notes as a markdown string."""
    tid = ticket.get("id", "")
    summary = ticket.get("summary", "No summary")

    lines = [
        f"# Ticket #{tid}: {summary}",
        "",
        "| Field | Value |",
        "|-------|-------|",
        f"| ID | {tid} |",
        f"| Status | {field(ticket, 'status', 'name')} |",
        f"| Priority | {field(ticket, 'priority', 'name')} |",
        f"| Board | {field(ticket, 'board', 'name')} |",
        f"| Company | {field(ticket, 'company', 'name')} |",
        f"| Contact | {ticket.get('contactName', '')} |",
        f"| Type | {field(ticket, 'type', 'name')} |",
        f"| Sub-Type | {field(ticket, 'subType', 'name')} |",
        f"| Date Entered | {ticket.get('dateEntered', '')} |",
        f"| Last Updated | {field(ticket, '_info', 'lastUpdated')} |",
        f"| Assigned To | {field(ticket, 'owner', 'name')} |",
        "",
    ]

    # Description
    description = ticket.get("initialDescription") or ticket.get("initialInternalAnalysis") or ""
    lines.append("## Description")
    lines.append("")
    lines.append(description.strip() if description else "*No description provided.*")
    lines.append("")

    # Notes
    lines.append("## Notes")
    lines.append("")
    if notes:
        for note in sorted(notes, key=lambda n: n.get("dateCreated", ""), reverse=True):
            author = note.get("createdBy", "Unknown")
            date = note.get("dateCreated", "")
            text = note.get("text", "").strip()
            internal = " (Internal)" if note.get("internalFlag") else ""
            lines.append(f"### {date} — {author}{internal}")
            lines.append("")
            lines.append(text if text else "*Empty note.*")
            lines.append("")
    else:
        lines.append("*No notes.*")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    client = connect()

    print("Fetching open tickets...")
    tickets = list(client.service.tickets.get_all(conditions="closedFlag=false"))
    print(f"Found {len(tickets)} open tickets.")

    incomplete: list[int] = []

    for i, ticket in enumerate(tickets, 1):
        tid = ticket["id"]
        summary = ticket.get("summary", "no-summary")

        # Fetch notes for this ticket. Continuing past one unreadable ticket is
        # right -- it should not cost the other thousand -- but the file written
        # for it is incomplete, so the ticket is recorded and the run exits
        # non-zero rather than reporting a clean "Done".
        try:
            notes = client.service.tickets.child(tid, "notes").get(page_size=1000)
        except ConnectWiseError as exc:
            print(f"  Warning: could not fetch notes for #{tid}: {exc}")
            incomplete.append(tid)
            notes = []

        md = ticket_to_markdown(ticket, notes)
        filename = f"{tid}_{sanitize_filename(summary)}.md"
        filepath = os.path.join(OUTPUT_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(md)

        print(f"  [{i}/{len(tickets)}] #{tid} -> {filename}")

    print(f"\nDone. {len(tickets)} markdown files written to {OUTPUT_DIR}")

    if incomplete:
        print(f"{len(incomplete)} written without notes: {incomplete}")
        sys.exit(1)


if __name__ == "__main__":
    main()
