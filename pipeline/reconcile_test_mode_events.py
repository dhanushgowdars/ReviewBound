"""One-shot bounded reconciliation command; this is not a worker or scheduler."""

from __future__ import annotations

import argparse
import json

from api.config import DatabaseSettings, TestModeSettings
from api.providers.razorpay import RazorpayPaymentClient
from api.services.test_mode import TestModeService


def reconcile(*, limit: int = 100) -> dict[str, int]:
    settings = TestModeSettings.from_environment()
    if settings.evidence_source != "provider_test_mode":
        raise RuntimeError("the command requires server-controlled provider_test_mode configuration")
    assert settings.razorpay_key_id is not None
    assert settings.razorpay_key_secret is not None
    client = RazorpayPaymentClient(
        settings.razorpay_key_id,
        settings.razorpay_key_secret,
        settings.account_fingerprint,
    )
    service = TestModeService(DatabaseSettings.from_environment().url, settings)
    return service.reconcile(client, limit=limit)


def main() -> int:
    parser = argparse.ArgumentParser(description="Reconcile due Test Mode webhook receipts once")
    parser.add_argument("--limit", type=int, default=100, choices=range(1, 101))
    arguments = parser.parse_args()
    print(json.dumps(reconcile(limit=arguments.limit), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
