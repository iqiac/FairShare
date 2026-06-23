# ADR-001: Devbox as primary dev environment over Nix flake

**Date:** May 2026

## Context

Reproducible development environments are needed for both local development and CI. Two
options were evaluated: a Nix flake (native to the NixOS host) and Devbox (a Nix-backed
tool with a simpler interface).
 
## Decision

Use Devbox as the primary dev environment. A Nix flake is not maintained for this project.
 
## Alternatives considered

- **Nix flake only**: perfect reproducibility, native NixOS integration. Steep learning curve.
- **Nix flake + Devbox**: both maintained in parallel. Covers all bases but doubles the
  maintenance surface for environment config.
- **Docker dev container (VS Code devcontainers / docker compose up)**: strong reproducibility,
  works on any OS with Docker installed, good IDE integration via the Dev Containers spec.
  But introduces a Docker layer overhead and potential container-in-container complexity in CI/CD.
- **No reproducible environment**: just document required tools. Simplest, but "works on my
  machine" problems are inevitable across contributors.

## Consequences

- `devbox shell` is the single entry point for all contributors — one command, no Nix knowledge needed.
- `devbox.json` defines all scripts and hooks needed in a single centralized file.
- Devbox is backed by Nix under the hood, so packages are still pinned and reproducible.
- CI directly uses scripts defined in `devbox.json`.
