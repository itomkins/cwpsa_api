"""Discover the ConnectWise Manage codebase path for a given instance."""

from __future__ import annotations

import httpx

from cwpsa_api.exceptions import ConnectWiseError


def discover_codebase(host: str, company_name: str) -> str:
    """Query the companyinfo endpoint to discover the codebase path.

    Args:
        host: ConnectWise host (e.g. ``api-na.myconnectwise.net``).
        company_name: The company identifier used to log into ConnectWise.

    Returns:
        The codebase string (e.g. ``v4_6_release``), stripped of any trailing slash.

    Raises:
        ConnectWiseError: If the request fails or the response is missing the Codebase field.
    """
    url = f"https://{host}/login/companyinfo/{company_name}"
    try:
        resp = httpx.get(url, timeout=15.0)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise ConnectWiseError(
            f"Failed to discover codebase from {url}: {exc}",
        ) from exc

    data = resp.json()
    codebase = data.get("Codebase") or data.get("codebase")
    if not codebase:
        raise ConnectWiseError(
            f"Codebase field missing from companyinfo response: {data!r}",
        )
    return codebase.strip("/")
