{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.wayland.touchscreen-workarounds.auto-osk;
in
{
  options = {
    wayland.touchscreen-workarounds.auto-osk = {
      enable = lib.mkEnableOption "automatically toggling wvkbd in input focus (requires fcitx5)";

      package = lib.mkOption {
        type = lib.types.package;
        default = pkgs.callPackage ./package.nix { };
        defaultText = "auto_osk (from this repo)";
        description = "Package to use.";
      };

      debounce-delay = lib.mkOption {
        type = lib.types.float;
        default = 0.3;
        description = ''
          Delay to trigger the osk. This is to workaround some programs
          repeatedly popping up text-input event (such as nemo when opening
          a new tab), and reduce flickering when switching between windows.
        '';
      };

      ignore-keyboards = lib.mkOption {
        type = with lib.types; listOf str;
        default = [ ];
        example = [
          "AT Translated Set 2 keyboard"
          "Asus Keyboard"
        ];
        description = ''
          Ignored device names when detecting physical keyboards.
          You can run auto_osk manually, plug and unplug keyboard to find those
          devices that don't disappear but have keyboard in their names.
        '';
      };

      fcitx5Package = lib.mkOption {
        type = lib.types.package;
        default = config.i18n.inputMethod.package;
        defaultText = "config.i18n.inputMethod.package";
        description = "
          Package to use for fcitx5.
        ";
      };

      wvkbdPackage = lib.mkPackageOption pkgs "wvkbd" {
        description = ''
          Package to use for wvkbd. Use wvkbd-deskintl in this flake to get
          better support on tablets.
        '';
      };

      wvkbdArgs = lib.mkOption {
        type =
          with lib.types;
          attrsOf (oneOf [
            bool
            int
            str
          ]);
        default = { };
        example = {
          bg = "1e1e2e";
          fg = "45475a";
          fg-sp = "313244";
          text = "cdd64f";
          text-sp = "bac2de";
          press = "9399b2";
          press-sp = "7f849c";
          fn = "JetBrainsMono Nerd Font Propo 17";
          R = 8;
        };
        description = ''
          Arguments passed to wvkbd. `--hidden` is already passed, so don't
          have to specify again. For other arguments, check `--help`.
          The example is a catppuccin mocha theme with custom font.
        '';
      };
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = cfg.enable -> config.i18n.inputMethod.type == "fcitx5";
        message = ''
          In order to use this module, you must enable fcitx5 in home-manager.
        '';
      }
      {
        assertion = cfg.enable -> config.i18n.inputMethod.fcitx5.waylandFrontend;
        message = ''
          In order to use this module, you must let fcitx5 use wayland frontend.
        '';
      }
    ];

    systemd.user.services.fcitx5-daemon = {
      Service.ExecStart = lib.mkForce (lib.getExe cfg.package);
    };

    xdg.configFile."touchscreen-workarounds/auto_osk.json".text = builtins.toJSON {
      debounce_delay = cfg.debounce-delay;
      ignore_keyboards = cfg.ignore-keyboards;
      fcitx5_exec = "${cfg.fcitx5Package}/bin/fcitx5";
      wvkbd_exec = lib.getExe cfg.wvkbdPackage;
      wvkbd_args =
        let
          optionFormat =
            optionName:
            let
              isLong = builtins.stringLength optionName > 1;
            in
            {
              option = if isLong then "--${optionName}" else "-${optionName}";
              explicitBool = false;
              sep = null;
            };
        in
        lib.cli.toCommandLine optionFormat cfg.wvkbdArgs;
    };
  };
}
