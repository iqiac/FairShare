{
  pkgs,
  lib,
}: let
  read = file: lib.strings.trim (builtins.readFile file);
  pythonVersion = lib.versions.majorMinor (read ../backend/.python-version);
  nodeMajor = lib.versions.major (lib.removePrefix "v" (read ../frontend/.nvmrc));
in {
  python = pkgs."python${lib.replaceStrings ["."] [""] pythonVersion}";
  nodejs = pkgs."nodejs_${nodeMajor}";
}
