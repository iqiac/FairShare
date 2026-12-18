{
  pkgs,
  lib,
  config,
  ...
}: let
  inherit (import ../nix/versions.nix {inherit pkgs lib;}) nodejs;
  fe = cmd: ''
    set -euo pipefail
    cd "$DEVENV_ROOT/frontend"
    ${cmd}
  '';
in {
  languages.javascript = {
    enable = true;
    directory = "./frontend";
    package = nodejs;
    npm = {
      enable = true;
      install.enable = true; # `npm install` on shell entry
    };
  };

  # `devenv --profile frontend up` -> vite dev server
  processes = lib.optionalAttrs (!config.devenv.isTesting) {
    web.exec = "fe-dev";
  };

  scripts = {
    fe-dev.exec = fe "npm run dev";
    fe-build.exec = fe "npm run build";
    fe-lint.exec = fe ''
      npm run lint
      npm run typecheck
    '';
    fe-tests.exec = fe ''npx vitest run "$@"'';
    fe-audit.exec = fe ''
      npm audit --omit-dev --audit-level=high
      npm audit signatures
    '';
    fe-api-gen.exec = fe "npx openapi-typescript ../backend/openapi.json -o src/api/schema.ts";
  };

  enterTest = fe ''
    fe-lint
    fe-tests
  '';
}
