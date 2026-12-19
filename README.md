# FairShare

[![Backend CI](https://github.com/iqiac/FairShare/actions/workflows/backend-ci.yml/badge.svg?branch=main)](https://github.com/iqiac/FairShare/actions/workflows/backend-ci.yml)
[![Frontend CI](https://github.com/iqiac/FairShare/actions/workflows/frontend-ci.yml/badge.svg?branch=main)](https://github.com/iqiac/FairShare/actions/workflows/frontend-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-19-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

I got annoyed by the limitations and ads on Splitwise's free version.
So I built my own app for splitting shared expenses with friends, which I also intend to host myself for personal usage.
This will probably be rewritten in Rust some time later (as all things will be), or not, we'll see.

## Status

- [x] Backend: groups, expenses, balances, payments, cookie auth
- [ ] Backend (TBD): email verification, password reset
- [x] Frontend: login, registration, groups
- [ ] Frontend: join via link, expenses, settling up
- [ ] Deployment on the Pi
- [ ] Installable app (PWA) with push notifications

## Getting started

You need [Nix](https://nixos.org/download/) and [devenv](https://devenv.sh/getting-started/).
Everything else, including Python, Node and PostgreSQL, comes from the development
environment.

```bash
devenv --profile fullstack up
```

This starts PostgreSQL, the API and the Vite dev server together. Then open:

- **App**: <http://localhost:5173>. Create an account through "Create one".
- **API docs**: <http://localhost:8000/api/docs>

### Profiles

The development environment is split into profiles, so working on one side doesn't
install the other's tools.

| Command | What you get |
|---|---|
| `devenv shell` | Repository-wide tools: gitleaks, prettier, Caddy |
| `devenv --profile backend shell` | Python, uv, PostgreSQL, the `be-*` scripts |
| `devenv --profile frontend shell` | Node, npm, the `fe-*` scripts |
| `devenv --profile fullstack shell` | Both, plus `api-sync` |

Git hooks are installed on shell entry: gitleaks and the backend linter before each
commit, the backend tests before each push.

## Deployment

Production runs as three rootless Podman containers: PostgreSQL, the API, and Caddy
serving the frontend and proxying `/api`. The images are built with Nix.

```bash
nix run .#backend-image.copyToPodman
nix run .#frontend-image.copyToPodman
podman-compose -f deploy/compose.yml up -d
```

Secrets go in `deploy/.env`; [`deploy/compose.yml`](deploy/compose.yml) lists the
variables. The frontend container serves plain HTTP on port 8080 and expects a reverse
proxy that terminates TLS in front of it: logins rely on a `Secure` cookie, which
browsers only send over HTTPS or to `localhost`.

## Documentation

- [Architecture](docs/architecture.md): components, backend layers, frontend rules
- [Data model](docs/data-model.md): schema, write rules, how balances are computed
- [Decision records](docs/adr/README.md): what was decided, and the alternatives rejected

## License

[MIT](LICENSE)
