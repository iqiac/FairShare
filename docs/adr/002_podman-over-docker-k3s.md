# ADR-002: Podman over Docker and K3s

**Date:** May 2026

## Context

The app runs on a single Raspberry Pi 4B home server running NixOS. A container runtime is
needed production deployment.
 
## Decision

Use Podman with Podman Compose. No Docker daemon, no Kubernetes.
 
## Alternatives considered

- **Docker**: drop-in compatible with Podman Compose files, but requires a root daemon.
  Rootless Docker exists but is less mature than Podman's rootless mode. No compelling reason
  to prefer it given existing Podman familiarity.
- **K3s**: production-grade Kubernetes on a single node. Adds significant operational
  complexity (pod specs, services, ingress controllers, kubeconfig management) with no
  benefit at this scale.

## Consequences

- Rootless containers by default — better security posture on a home server.
- Podman Compose files are compatible with Docker Compose, so switching later is trivial.
- No container orchestration — if the RPi4 goes down, the app goes down. Acceptable for personal use.
- CI uses standard OCI images; no Podman-specific steps needed in GitHub Actions.
 
