"""List all ConnectWise members and their SSO (Microsoft 365) account records."""

from cw_settings import connect


def main() -> None:
    client = connect()

    print("Fetching members...")
    members = list(client.system.members.get_all())
    print(f"Found {len(members)} members.\n")

    print(
        f"{'ID':>6}  {'Username':<24}  {'Name':<30}  {'Active':<8}  "
        f"{'SSO Account (M365)':<40}  Azure AD Object ID"
    )
    print("-" * 135)
    for m in members:
        mid = m.get("id", "")
        username = m.get("identifier", "")
        name = f"{m.get('firstName', '')} {m.get('lastName', '')}".strip()
        active = "Yes" if not m.get("inactiveFlag", False) else "No"

        o365 = m.get("office365") or {}
        sso_email = o365.get("name", "") or "—"
        azure_id = o365.get("id", "") or "—"

        print(f"{mid:>6}  {username:<24}  {name:<30}  {active:<8}  {sso_email:<40}  {azure_id}")


if __name__ == "__main__":
    main()
