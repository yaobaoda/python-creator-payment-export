from src.fintech_export import ExportRequest, PaymentEvent, audit_message, build_csv


def test_audit_message_counts_only_settled_payments():
    request = ExportRequest(
        "creator-7",
        (
            PaymentEvent("a", "creator-7", 1250, "USD", "settled", "2026-01-01"),
            PaymentEvent("b", "creator-7", 900, "USD", "pending", "2026-01-02"),
        ),
    )
    assert audit_message(request) == "creator=creator-7 settled_cents=1250 events=2"
    assert b"event_id,creator_id" in build_csv(request)
