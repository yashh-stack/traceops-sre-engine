# TraceOps SRE Engine - Google Cloud Deployment Guide

Native Google Cloud deployment guide for **TraceOps SRE Engine** (Google Cloud AI Builder Cup 2026).

---

## Architecture Overview

TraceOps SRE Engine runs natively on Google Cloud serverless and managed infrastructure:

- **Compute:** Google Cloud Run (Containerized FastAPI service with `uvloop` concurrency)
- **AI / Multimodal Reasoning:** Vertex AI & Gemini 1.5 Pro (`google-generativeai`)
- **Telemetry Ingestion:** Cloud Logging Sink $\rightarrow$ Google Cloud Pub/Sub (`traceops-incident-events`) $\rightarrow$ Cloud Run push trigger
- **Incident State Ledger:** Google Cloud Firestore (collection `traceops_incidents`)
- **Distributed Tracing:** OpenTelemetry Google Cloud Trace W3C propagation (`X-Cloud-Trace-Context`)
- **Vector Knowledge Base:** Cloud SQL for PostgreSQL 16 with `pgvector`

---

## 1. Declarative Infrastructure Provisioning (Terraform)

Provision the Cloud Run service, Pub/Sub incident topic, and Cloud Logging sink using Terraform:

```bash
cd terraform
terraform init
terraform plan -var="project_id=builder-cup-511710" -var="region=us-central1"
terraform apply -auto-approve -var="project_id=builder-cup-511710" -var="region=us-central1"
```

---

## 2. Automated Container Build & Deployment (Cloud Build)

Deploy the multi-stage production Docker container directly to Google Cloud Run:

```bash
gcloud builds submit --config cloudbuild.yaml .
```

`cloudbuild.yaml` automatically:
1. Builds the container image `gcr.io/builder-cup-511710/traceops-sre-engine:$BUILD_ID`.
2. Pushes the image to Google Container Registry.
3. Deploys to Google Cloud Run in `us-central1` with:
   - Memory: `2Gi`
   - CPU: `2`
   - Min instances: `0` (scale-to-zero efficiency)
   - Max instances: `3`
   - Workers: `2` (`uvloop` event loop)

---

## 3. Environment Variables Reference

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `GCP_PROJECT` | Target Google Cloud Project ID | `builder-cup-511710` |
| `REGION` | Google Cloud Region | `us-central1` |
| `PORT` | Cloud Run Ingress HTTP Port | `8080` |
| `MODEL_NAME` | Vertex AI Gemini Model | `gemini-1.5-pro` |
| `GEMINI_API_KEY` | Gemini API Key (or Application Default Credentials) | Platform Secret |
| `DATABASE_URL` | Cloud SQL PostgreSQL 16 (pgvector) connection string | `postgresql+psycopg://...` |
| `FIRESTORE_COLLECTION` | Firestore ledger collection name | `traceops_incidents` |
| `PUBSUB_TOPIC` | Pub/Sub topic for Cloud Logging event ingestion | `traceops-incident-events` |

---

## 4. Verification & Health Probes

- **Liveness & Readiness Probe:**
  ```bash
  curl -f https://traceops-sre-engine-5l2wymqnga-uc.a.run.app/healthz
  ```
- **Automated Verification Suite:**
  ```bash
  python -m unittest tests.test_sre_engine_audit
  ```
