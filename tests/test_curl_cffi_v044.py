"""Regression: v0.12.44 wires curl_cffi (Python-native Chrome TLS
impersonation) into every non-browser HTTP site, closing the proxy-view
TLS gap that patchright chromium can't cover from the browser side."""
import inspect
import pathlib


def test_curl_cffi_wrapper_exists():
    from ghosttraffic.stealth_native import cffi_client
    src = inspect.getsource(cffi_client)
    assert "def get" in src
    assert "def post" in src
    assert "impersonate" in src
    assert "chrome" in src.lower()


def test_canary_uses_curl_cffi_first():
    """3-tier strategy: curl_cffi → curl-impersonate binary → httpx."""
    src = pathlib.Path("src/ghosttraffic/proxies/canary.py").read_text(encoding="utf-8")
    # Tier 1 must come first
    cffi_pos = src.find("curl_cffi_available()")
    impersonate_pos = src.find("curl_impersonate_available()")
    httpx_pos = src.find("httpx.Client(proxy=proxy_url")
    assert 0 < cffi_pos < impersonate_pos < httpx_pos, (
        "canary.py must try curl_cffi, then curl-impersonate, then httpx"
    )


def test_dns_resolver_check_prefers_curl_cffi():
    src = pathlib.Path("src/ghosttraffic/proxies/canary.py").read_text(encoding="utf-8")
    # _dns_resolver_check must include the cffi path
    dns_fn = src[src.find("def _dns_resolver_check"):
                  src.find("def _dns_resolver_check")+1200]
    assert "curl_cffi_available" in dns_fn


def test_stealth_status_reports_curl_cffi():
    src = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    layers = src[src.find("def stealth_status"):
                 src.find("def stealth_status")+2500]
    assert '"curl_cffi"' in layers
    assert '"patchright_engine"' in layers


def test_pyproject_has_curl_cffi():
    text = pathlib.Path("pyproject.toml").read_text(encoding="utf-8")
    assert "curl_cffi" in text


def test_backend_spec_collects_curl_cffi():
    text = pathlib.Path("build/backend.spec").read_text(encoding="utf-8")
    assert '"curl_cffi"' in text
