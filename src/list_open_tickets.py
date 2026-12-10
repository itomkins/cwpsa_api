"""List every company, then the open tickets of the first one.

Calls the live ConnectWise API with the credentials from cw_settings.
"""

from cw_settings import connect


def main() -> None:
    client = connect()

    # List all companies
    companies = client.company.companies.get(page_size=1000)
    for company in companies:
        print(f"{company['id']:>6}  {company.get('identifier', ''):<20}  {company.get('name', '')}")

    # Fetch open tickets for the first company
    if companies:
        first = companies[0]
        print(f"\nTickets for {first.get('name', first['id'])}:")
        print("-" * 80)
        tickets = client.service.tickets.get(
            conditions=f"company/id={first['id']} and closedFlag=false",
            page_size=1000,
        )
        for ticket in tickets:
            status = ticket.get("status", {}).get("name", "")
            print(f"  #{ticket['id']:<8} [{status}]  {ticket.get('summary', '')}")
        print(f"\nTotal: {len(tickets)} tickets")


if __name__ == "__main__":
    main()
