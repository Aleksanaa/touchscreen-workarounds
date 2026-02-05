{
  description = "workaround for touchscreen device";

  inputs = {
    flake-parts.url = "github:hercules-ci/flake-parts";
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
  };

  outputs = inputs: inputs.flake-parts.lib.mkFlake { inherit inputs; } {
    systems = [ "x86_64-linux" "aarch64-linux" ];
    perSystem = { pkgs, system, ... }: {
      packages = {
        wvkbd-deskintl = pkgs.wvkbd.overrideAttrs (prev: {
          postPatch = ''
            substituteInPlace config.mk \
              --replace-fail 'LAYOUT = mobintl' 'LAYOUT = deskintl'
          '';

          meta = prev.meta // {
            mainProgram = "wvkbd-deskintl";
          };
        });
        auto_osk = pkgs.callPackage ./src/auto_osk/package.nix { };
      };
      devShells = {
        default = pkgs.mkShell {
          packages = [
            (pkgs.python3.withPackages (p: [
              p.black
              p.pyudev
            ]))
            inputs.self.packages.${system}.wvkbd-deskintl
          ];
        };
      };
    };

    flake = {
      homeModules = {
        auto_osk = ./src/auto_osk/module.nix;
      };
    };
  };
}
