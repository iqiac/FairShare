{
  description = "fairshare - production container images (nix2container)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";

    nix2container = {
      url = "github:nlewo/nix2container";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    pyproject-nix = {
      url = "github:pyproject-nix/pyproject.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    uv2nix = {
      url = "github:pyproject-nix/uv2nix";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    pyproject-build-systems = {
      url = "github:pyproject-nix/build-system-pkgs";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.uv2nix.follows = "uv2nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = {
    nixpkgs,
    nix2container,
    pyproject-nix,
    uv2nix,
    pyproject-build-systems,
    ...
  }: let
    inherit (nixpkgs) lib;
    systems = ["aarch64-linux" "x86_64-linux"];
    forAllSystems = f: lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});

    workspace = uv2nix.lib.workspace.loadWorkspace {workspaceRoot = ./backend;};
    uvOverlay = workspace.mkPyprojectOverlay {sourcePreference = "wheel";};
  in {
    packages = forAllSystems (
      pkgs: let
        n2c = nix2container.packages.${pkgs.stdenv.hostPlatform.system}.nix2container;
        # Same versions as dev/test: from backend/.python-version and frontend/.nvmrc
        inherit (import ./nix/versions.nix {inherit pkgs lib;}) python nodejs;

        # --------------------------------------------------- backend
        pythonSet =
          (pkgs.callPackage pyproject-nix.build.packages {inherit python;}).overrideScope
          (lib.composeManyExtensions [
            pyproject-build-systems.overlays.default
            uvOverlay
          ]);

        # Runtime deps only - no pytest/ruff/ty in the image
        backendVenv = pythonSet.mkVirtualEnv "fairshare-backend-env" workspace.deps.default;

        # Only what the app needs at runtime.
        backendSrc = lib.fileset.toSource {
          root = ./backend;
          fileset = lib.fileset.unions [
            ./backend/app
            ./backend/alembic
            ./backend/alembic.ini
          ];
        };

        backendStart = pkgs.writeShellApplication {
          name = "fairshare-backend";
          runtimeInputs = [backendVenv];
          text = ''
            cd ${backendSrc}
            if [ "''${RUN_MIGRATIONS:-1}" = "1" ]; then
              alembic upgrade head
            fi
            # Only reachable through the internal podman network -> trust the proxy.
            exec uvicorn app.main:app --host 0.0.0.0 --port 8000 \
            --proxy-headers --forwarded-allow-ips '*'
          '';
        };

        backend-image = n2c.buildImage {
          name = "localhost/fairshare-backend";
          tag = "latest";
          config = {
            Entrypoint = [(lib.getExe backendStart)];
            User = "65534:65534";
            Env = [
              "PYTHONUNBUFFERED=1"
              "PYTHONDONTWRITEBYTECODE=1"
              "SSL_CERT_FILE=${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
            ];
            ExposedPorts."8000/tcp" = {};
          };
          # Deps in their own layer: code changes don't re-push the venv.
          layers = [(n2c.buildLayer {deps = [backendVenv];})];
        };

        # -------------------------------------------------- frontend
        frontend-dist = pkgs.buildNpmPackage {
          pname = "fairshare-frontend";
          version = "0.0.0";
          src = ./frontend;
          inherit nodejs;
          npmDeps = pkgs.importNpmLock {npmRoot = ./frontend;};
          npmConfigHook = pkgs.importNpmLock.npmConfigHook;
          installPhase = ''
            runHook preInstall
            cp -r dist $out
            runHook postInstall
          '';
        };

        # Caddy is the only container with a published port: it serves the
        # SPA and proxies /api to the backend over the internal network.
        frontend-root = pkgs.runCommand "fairshare-frontend-root" {} ''
          mkdir -p $out/srv $out/etc/caddy
          cp -r ${frontend-dist}/. $out/srv/
          cp ${./deploy/Caddyfile} $out/etc/caddy/Caddyfile
        '';

        frontend-image = n2c.buildImage {
          name = "localhost/fairshare-frontend";
          tag = "latest";
          copyToRoot = [frontend-root]; # -> /srv/... and /etc/caddy/Caddyfile
          config = {
            Entrypoint = [
              (lib.getExe pkgs.caddy)
              "run"
              "--config"
              "/etc/caddy/Caddyfile"
              "--adapter"
              "caddyfile"
            ];
            User = "65534:65534";
            Env = [
              "XDG_CONFIG_HOME=/tmp/caddy"
              "XDG_DATA_HOME=/tmp/caddy"
            ];
            ExposedPorts."8080/tcp" = {};
          };
        };
      in {
        inherit
          backend-image
          frontend-image
          backendVenv
          frontend-dist
          ;
      }
    );
  };
}
