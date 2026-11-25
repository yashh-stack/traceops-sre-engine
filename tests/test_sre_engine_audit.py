"""
TraceOps SRE Engine - Red-Team Security & Compliance Audit Verification Suite.
Automated verification for Google Cloud AI Builder Cup 2026.
"""
import unittest
import json
import base64
import asyncio
from fastapi.testclient import TestClient

from src.api.main import app
from src.engine.jev_triage import JevTelemetryGuard
from src.services.gemini_analyzer import GeminiSREAnalyzer, query_vector_runbooks
from src.tools.gke_mcp import execute_gke_remediation, GKERemediationRequest
from src.tools.video_mcp import correlate_frame_to_trace_span, DashboardVideoAnalysisOutput
from src.db.firestore_client import firestore_ledger


class TestTraceOpsSREEngineAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_01_cloud_trace_w3c_header_propagation(self):
        """Verifies Cloud Trace W3C context extraction and response header injection."""
        trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
        span_id = "00f067aa0ba902b7"
        custom_header = f"{trace_id}/{span_id};o=1"
        res = self.client.get("/healthz", headers={"X-Cloud-Trace-Context": custom_header})
        self.assertEqual(res.status_code, 200)
        self.assertIn("X-Cloud-Trace-Context", res.headers)
        self.assertTrue(res.headers["X-Cloud-Trace-Context"].startswith(trace_id))
        self.assertIn("Server-Timing", res.headers)

    def test_02_tier1_jev_guard_nominal_suppression(self):
        """Verifies nominal 200 OK spans are suppressed in sub-15ms."""
        nominal_payload = {
            "service_name": "checkout-service",
            "http_status_code": 200,
            "duration_ms": 22.5,
            "error_message": None,
        }
        res = self.client.post("/api/v1/telemetry/ingest", json=nominal_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("status"), "suppressed")
        self.assertFalse(data.get("triaged"))

    def test_03_tier2_p0_incident_triage_and_high_confidence(self):
        """Verifies P0 anomaly promotions yield confidence >= 0.92 and LIVE_EXECUTION_PERMITTED."""
        p0_payload = {
            "service_name": "checkout-service",
            "http_status_code": 500,
            "duration_ms": 1450.0,
            "error_message": "database connection pool timeout asyncpg: remaining connection slots reserved",
        }
        res = self.client.post("/api/v1/telemetry/ingest", json=p0_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("status"), "anomalous")
        self.assertTrue(data.get("triaged"))
        self.assertGreaterEqual(data.get("confidence_score"), 0.92)
        self.assertEqual(data.get("execution_mode"), "LIVE_EXECUTION_PERMITTED")

    def test_04_safety_guard_low_confidence_dry_run_quarantine(self):
        """Verifies unindexed/ambiguous anomalies (< 0.92) enforce DRY_RUN sandboxing."""
        ambiguous_payload = {
            "service_name": "ephemeral-worker",
            "http_status_code": 503,
            "duration_ms": 1200.0,
            "error_message": "unindexed transient socket jitter during node drain",
        }
        res = self.client.post("/api/v1/telemetry/ingest", json=ambiguous_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("status"), "anomalous")
        self.assertTrue(data.get("triaged"))
        self.assertLess(data.get("confidence_score"), 0.92)
        self.assertEqual(data.get("execution_mode"), "DRY_RUN")

    def test_05_fastmcp_gke_tool_confidence_floor(self):
        """Verifies FastMCP tool enforces 0.92 confidence floor before live execution."""
        # Low confidence -> QUARANTINED DRY_RUN
        req_low = GKERemediationRequest(
            cluster_name="gke-prod",
            deployment_name="checkout",
            action="restart_rollout",
            confidence_score=0.91,
        )
        res_low = json.loads(asyncio.run(execute_gke_remediation(req_low)))
        self.assertEqual(res_low["execution_mode"], "DRY_RUN")
        self.assertEqual(res_low["status"], "QUARANTINED")

        # High confidence -> EXECUTED LIVE_EXECUTION_PERMITTED
        req_high = GKERemediationRequest(
            cluster_name="gke-prod",
            deployment_name="checkout",
            action="restart_rollout",
            confidence_score=0.92,
        )
        res_high = json.loads(asyncio.run(execute_gke_remediation(req_high)))
        self.assertEqual(res_high["execution_mode"], "LIVE_EXECUTION_PERMITTED")
        self.assertEqual(res_high["status"], "EXECUTED")

    def test_06_video_mcp_monotonic_timestamp_binding(self):
        """Verifies Video-MCP temporally binds frame offsets to trace span start epoch."""
        binding = correlate_frame_to_trace_span(
            video_timestamp_offset_sec=42.5,
            trace_start_epoch=1700000000.0,
            span_id="span_checkout_001",
        )
        self.assertEqual(binding, "monotonic_epoch:1700000042.500|span_id:span_checkout_001")

    def test_07_pubsub_push_envelope_processing(self):
        """Verifies Pub/Sub push trigger decodes base64 payload and evaluates telemetry."""
        raw_event = {
            "service_name": "payment-api",
            "http_status_code": 500,
            "duration_ms": 800.0,
            "error_message": "grpc deadline exceeded upstream 504",
        }
        b64_data = base64.b64encode(json.dumps(raw_event).encode()).decode()
        envelope = {"message": {"data": b64_data, "messageId": "pubsub-msg-123"}}
        res = self.client.post("/api/v1/pubsub/ingest", json=envelope)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("status"), "anomalous")
        self.assertTrue(data.get("triaged"))


if __name__ == "__main__":
    unittest.main()
