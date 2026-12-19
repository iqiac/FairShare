# Loaded by `devenv --profile backend`
# String paths are relative to the repo/devenv root
# Nix paths are relative to this file
{
  pkgs,
  lib,
  config,
  ...
}: let
  inherit (import ../nix/versions.nix {inherit pkgs lib;}) python;

  # Scripts run from $PWD, so each one cds into backend/ first
  be = cmd: ''
    set -euo pipefail
    cd "$DEVENV_ROOT/backend"
    ${cmd}
  '';
in {
  env = {
    APP_ENV = "development";
    DB_HOST = "127.0.0.1";
    DB_PORT = "5432";
    DB_NAME = "fairshare";
    DB_USER = "fairshare";
    DB_PASSWORD = "fairshare";
    SECRET_KEY = "dev-only-insecure-secret-key-do-not-use-in-production";
    DEBUG = "true";
    # Use Nix python; never let uv download its own interpreter
    UV_PYTHON_DOWNLOADS = "never";
  };

  languages.python = {
    enable = true;
    directory = "./backend";
    package = python;
    uv.enable = true;
  };

  services.postgres = {
    enable = true;
    package = pkgs.postgresql_19;
    listen_addresses = config.env.DB_HOST;
    port = lib.toInt config.env.DB_PORT;
    initialDatabases = [
      {
        name = config.env.DB_NAME;
        user = config.env.DB_USER;
        pass = config.env.DB_PASSWORD;
      }
    ];
  };

  # `devenv --profile backend up` -> postgres + API. Skipped by `devenv test`.
  processes = lib.optionalAttrs (!config.devenv.isTesting) {
    api = {
      exec = ''
        be-migrate
        be-dev
      '';
      after = ["devenv:processes:postgres"];
    };
  };

  scripts = {
    be-dev.exec = be "uv run fastapi dev app/main.py";
    be-tests.exec = be ''uv run pytest "$@"'';
    be-lint.exec = be ''
      uv run ruff check .
      uv run ruff format --check .
      uv run ty check
    '';
    be-fmt.exec = be "uv run ruff format .";
    be-audit.exec = be "uv audit --locked --preview-features audit-command";
    be-migrate.exec = be "uv run alembic upgrade head";
    be-migrate-sql.exec = be ''
      uv run alembic upgrade head --sql > "migrations_$(date +%Y%m%d_%H%M%S).sql"
    '';
    be-migrate-down.exec = be "uv run alembic downgrade -1";
    be-migration-gen.exec = be ''
      uv run alembic revision --autogenerate -m "''${1:?usage: be-migration-gen <message>}"
    '';
    be-migration-check.exec = be "uv run alembic check";
    be-openapi.exec = be ''
      uv run python -c 'import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))' > openapi.json
    '';
  };

  # `devenv --profile backend test`: starts postgres, waits until ready, runs
  enterTest = be ''
    export APP_ENV=test DEBUG=false
    export TEST_DATABASE_URL="postgresql+asyncpg://$DB_USER:$DB_PASSWORD@$DB_HOST:$DB_PORT/$DB_NAME"
    be-migrate
    be-migration-check
    be-tests
  '';
}
