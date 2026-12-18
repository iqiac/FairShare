# One devenv project for whole repo
# `devenv shell`                      base: gitleaks, prettier, podman, etc.
# `devenv --profile backend shell`    + python/uv, postgres, be-* scripts
# `devenv --profile frontend shell`   + node/npm, fe-* scripts
# `devenv --profile fullstack up`     + postgres + API + vite together
{
  pkgs,
  lib,
  ...
}: let
  inProfile = profile:
    pkgs.writeShellScript "in-${profile}" ''
      exec devenv --profile ${profile} shell -- "$@"
    '';
in {
  # ------------------------------------------------------------ base
  packages = with pkgs; [
    gitleaks
    prettier
    caddy
    taplo
    podman-compose # for smoke-testing deploy/compose.yml locally
  ];

  git-hooks.hooks = {
    gitleaks.enable = true;

    caddy-fmt = {
      enable = true;
      name = "caddy fmt";
      entry = "${lib.getExe pkgs.caddy} fmt --overwrite";
      files = "(^|/)Caddyfile$";
    };

    be-lint = {
      enable = true;
      name = "backend lint";
      entry = "${inProfile "backend"} be-lint"; # uv-locked ruff/ty, same as CI
      files = "^backend/.*\\.py$";
      pass_filenames = false;
    };

    be-tests = {
      enable = true;
      name = "backend tests";
      entry = "${inProfile "backend"} be-tests";
      files = "^backend/.*\\.py$";
      pass_filenames = false;
      stages = ["pre-push"];
    };

    fe-lint = {
      enable = true;
      name = "frontend lint";
      entry = "${inProfile "frontend"} fe-lint";
      files = "^frontend/";
      pass_filenames = false;
    };

    fe-tests = {
      enable = true;
      name = "frontend tests";
      entry = "${inProfile "frontend"} fe-tests";
      files = "^frontend/";
      pass_filenames = false;
    };
  };

  # -------------------------------------------------------- profiles
  profiles = {
    backend.module = ./backend/dev.nix;
    frontend.module = ./frontend/dev.nix;

    fullstack = {
      extends = ["backend" "frontend"];
      module = {
        scripts.api-sync.exec = ''
          set -euo pipefail
          be-openapi
          fe-api-gen
        '';
      };
    };
  };
}
