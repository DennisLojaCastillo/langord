"""Tests af forhåndstjekket. httpx.MockTransport giver falske svar, så intet går på nettet."""

import re

import httpx
import pytest

from langord.precheck import PrecheckError, check_url


def client_for(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def html(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"})


def test_html_page_passes() -> None:
    assert check_url("https://zrm.dk/", 5, client_for(html)) == "https://zrm.dk/"


def test_redirect_returns_final_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "zrm.dk":
            return httpx.Response(301, headers={"location": "https://www.zrm.dk/"})
        return html(request)

    assert check_url("https://zrm.dk/", 5, client_for(handler)) == "https://www.zrm.dk/"


def test_missing_content_type_passes() -> None:
    client = client_for(lambda request: httpx.Response(200))
    assert check_url("https://zrm.dk/", 5, client) == "https://zrm.dk/"


@pytest.mark.parametrize(
    ("status", "message"),
    [(404, "Serveren svarede 404 (Not Found)"), (500, "Serveren svarede 500")],
)
def test_error_status_fails(status: int, message: str) -> None:
    client = client_for(lambda request: httpx.Response(status))
    with pytest.raises(PrecheckError, match=re.escape(message)):
        check_url("https://zrm.dk/", 5, client)


def test_pdf_is_not_a_web_page() -> None:
    client = client_for(lambda r: httpx.Response(200, headers={"content-type": "application/pdf"}))
    with pytest.raises(PrecheckError, match="ikke en webside, men application/pdf"):
        check_url("https://zrm.dk/fil.pdf", 5, client)


def test_unknown_domain_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Name or service not known", request=request)

    with pytest.raises(PrecheckError, match="Kunne ikke forbinde til findes-ikke.invalid"):
        check_url("https://findes-ikke.invalid/", 5, client_for(handler))


def test_timeout_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(PrecheckError, match="svarede ikke inden for 5 sekunder"):
        check_url("https://zrm.dk/", 5, client_for(handler))


def test_redirect_loop_fails() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": str(request.url)})

    with pytest.raises(PrecheckError, match="omdirigerer i ring"):
        check_url("https://zrm.dk/", 5, client_for(handler))
