# Monitoring & Observability

DevLLM ships with a local observability stack built around Prometheus and Grafana.

## What is included

- Backend `/metrics` endpoint via `prometheus_client`
- Prometheus scrape config for the backend and Prometheus itself
- Prometheus alert rules for uptime, 5xx rate, and latency
- Grafana provisioning for the Prometheus datasource
- Prebuilt dashboard for request rate, error rate, latency, and service health

## Run locally

```powershell
docker compose up --build
```

## Open

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

## Notes

- The `up` metric comes from Prometheus scrape status.
- Request and latency metrics come from the backend application.
