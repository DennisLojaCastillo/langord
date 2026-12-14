"""Hurtigt tjek af adressen med httpx, før browseren startes."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

HTML_TYPES = ("text/html", "application/xhtml+xml")


class PrecheckError(Exception):
    """Adressen kan ikke testes. Beskeden er klar til at blive vist for brugeren."""


def check_url(url: str, timeout_s: float, client: httpx.Client | None = None) -> str:
    """Tjek at adressen svarer med en webside. Returnerer adressen efter omdirigeringer."""
    own_client = client is None
    if client is None:
        client = httpx.Client(follow_redirects=True, timeout=timeout_s)
    try:
        # stream: kun headers hentes, så en stor fil ikke downloades for ingenting.
        with client.stream("GET", url) as response:
            if response.is_error:
                raise PrecheckError(
                    f"Serveren svarede {response.status_code} ({response.reason_phrase})"
                )
            content_type = response.headers.get("content-type", "")
            media_type = content_type.split(";")[0].strip().lower()
            if media_type and media_type not in HTML_TYPES:
                raise PrecheckError(f"Adressen er ikke en webside, men {media_type}")
            return str(response.url)
    except httpx.TooManyRedirects as e:
        raise PrecheckError("Siden omdirigerer i ring") from e
    except httpx.TimeoutException as e:
        raise PrecheckError(f"Siden svarede ikke inden for {timeout_s:g} sekunder") from e
    except httpx.ConnectError as e:
        host = urlparse(url).hostname
        raise PrecheckError(
            f"Kunne ikke forbinde til {host}. Tjek adressen og din internetforbindelse"
        ) from e
    except httpx.HTTPError as e:
        raise PrecheckError(f"Kunne ikke hente siden: {e}") from e
    finally:
        if own_client:
            client.close()
