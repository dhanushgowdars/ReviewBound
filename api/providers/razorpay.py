"""Read-only Razorpay Test Mode payment fetch with fail-closed transport rules."""

from __future__ import annotations

import base64
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ProviderError(Exception):
    code = "provider_unavailable"
    terminal = False


class ProviderTimeout(ProviderError):
    code = "provider_timeout"


class ProviderUnsafeResponse(ProviderError):
    code = "provider_unsafe_response"
    terminal = True


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RazorpayPaymentClient:
    BASE_URL = "https://api.razorpay.com/v1/payments/"

    def __init__(self, key_id: str, key_secret: str, account_fingerprint: str, *, opener=None):
        if not re.fullmatch(r"rzp_test_[A-Za-z0-9]+", key_id):
            raise ValueError("only Test Mode credentials are accepted")
        if not key_secret:
            raise ValueError("Test Mode key secret is required")
        self.authorization = base64.b64encode(f"{key_id}:{key_secret}".encode()).decode()
        self.account_fingerprint = account_fingerprint
        self.opener = opener or build_opener(_NoRedirect())

    def fetch_payment(self, payment_id: str) -> dict:
        if not re.fullmatch(r"pay_[A-Za-z0-9]+", payment_id):
            raise ProviderUnsafeResponse
        url = self.BASE_URL + payment_id
        request = Request(url, headers={"Authorization": f"Basic {self.authorization}",
                                        "Accept": "application/json"}, method="GET")
        try:
            with self.opener.open(request, timeout=2.0) as response:
                if response.geturl() != url:
                    raise ProviderUnsafeResponse
                raw = response.read(1_048_577)
                if len(raw) > 1_048_576:
                    raise ProviderUnsafeResponse
        except TimeoutError as error:
            raise ProviderTimeout from error
        except HTTPError as error:
            if 300 <= error.code < 400:
                raise ProviderUnsafeResponse from error
            raise ProviderError from error
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise ProviderTimeout from error
            raise ProviderError from error
        try:
            value = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ProviderUnsafeResponse from error
        if not isinstance(value, dict):
            raise ProviderUnsafeResponse
        return {**value, "account_fingerprint": self.account_fingerprint}
