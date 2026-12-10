"""Authentication — what each request carries to say who is calling.

:class:`~cwpsa_api.transport.HttpTransport` asks its :class:`Auth` for headers
on every HTTP attempt rather than fixing them when the client is built. A
ConnectWise integration key never changes, so for :class:`BasicAuth` that
distinction costs nothing; it is what lets an auth whose credential expires,
such as a bearer token, be expressed at all.
"""

from __future__ import annotations

import base64
from abc import ABC, abstractmethod
from collections.abc import Mapping
from types import MappingProxyType


class Auth(ABC):
    """Supplies the authentication headers for each request."""

    @abstractmethod
    def headers(self) -> Mapping[str, str]:
        """Headers for the next HTTP attempt.

        Called once per attempt, retries included, so an implementation whose
        credential expires can hand back a fresh one each time.
        """

    def refresh(self) -> bool:
        """Renew the credential after ConnectWise (or a gateway) answered 401.

        Return ``True`` if the credential was renewed and the request is worth
        repeating. The transport then retries it once, immediately; a second
        401 is raised as :class:`~cwpsa_api.exceptions.AuthenticationError`.
        A token cached until a margin before expiry can still be rejected
        after clock skew or a long request, which is what this is for.

        The default renews nothing and returns ``False``, so a 401 is raised
        straight away. That is right for :class:`BasicAuth`: an integration
        key that has been refused will be refused again.
        """
        return False


class BasicAuth(Auth):
    """A ConnectWise API member's integration key.

    ConnectWise wants HTTP Basic with ``companyId+publicKey`` as the username
    and the private key as the password, plus a ``clientId`` header naming the
    registered integration.
    """

    def __init__(self, company_id: str, public_key: str, private_key: str, client_id: str) -> None:
        self._company_id = company_id
        self._public_key = public_key
        token = base64.b64encode(f"{company_id}+{public_key}:{private_key}".encode()).decode()
        self._headers: Mapping[str, str] = MappingProxyType(
            {"Authorization": f"Basic {token}", "clientId": client_id}
        )

    def headers(self) -> Mapping[str, str]:
        return self._headers

    def __repr__(self) -> str:
        # Names the identity, never the secret: a repr ends up in tracebacks,
        # debugger panes and log lines.
        return f"BasicAuth(company_id={self._company_id!r}, public_key={self._public_key!r})"
