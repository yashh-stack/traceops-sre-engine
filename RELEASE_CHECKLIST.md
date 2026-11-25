# TraceOps SRE Engine - Release Checklist

- [ ] Python syntax and type check: `python -m compileall src tests`
- [ ] Run automated SRE engine audit suite: `python -m unittest tests.test_sre_engine_audit`
- [ ] Run Playwright/HTTP alignment verification: `python tests/verify_traceops_alignment.py`
- [ ] Terraform plan validation: `terraform -chdir=terraform plan`
- [ ] Cloud Run container build & deployment: `gcloud builds submit --config cloudbuild.yaml .`
- [ ] Ingress health probe verification: `GET /healthz` returns `200 OK`
- [ ] Cloud Trace W3C context propagation verified in response headers
- [ ] Tier-1 Jev Telemetry Guard verifies nominal span suppression (< 15ms)
- [ ] Tier-2 Gemini 1.5 Pro RCA verifies confidence score >= 0.92 on P0 incidents
- [ ] FastMCP safety quarantine verified (< 0.92 confidence restricted to `DRY_RUN`)
- [ ] Cloud Firestore ledger commits incident record to `traceops_incidents`
