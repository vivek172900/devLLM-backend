# Kubernetes Manifests

This directory is the Kubernetes entry point for DevLLM.

## Current state

- Namespace, config, secret, backend deployment, and service scaffolded
- Monitoring placeholders included
- External data services are expected to be provided separately or replaced with managed services

## Suggested next step

Pick one deployment style:

- Minikube / kind for local cluster testing
- Managed Kubernetes for cloud deployment

Then add the remaining platform-specific resources such as ingress, autoscaling, and managed service endpoints.
