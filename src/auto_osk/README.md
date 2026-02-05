# auto_osk

A simple tool to automatically toggle `wvkbd` based on input focus, leveraging `fcitx5`.

## Why this exists

I built this to trigger the keyboard on focus using `fcitx5`. It's quite a solution for CJK users who want to avoid hijacking the text-input protocol or switching their entire IME workflow to something like `maliit` just to get a working OSK.

It feels just like what you'd expect from an iPad or Windows tablet: click the input area and the keyboard appears; click somewhere else and it disappears. Thankfully, `fcitx5` exposes this event in debug mode, so we can listen on that.

## Hardware Support

It automatically detects physical keyboards, which makes it perfect for detachable 2-in-1 devices. I've tested this on my ROG Flow Z13 2025 running niri.

## Configuration

### JSON
If you're not using Nix, you can place a configuration file at `~/.config/touchscreen-workarounds/auto_osk.json`.

```json
{
  "debounce_delay": 0.3,
  "ignored_keyboards": [
    "AT Translated Set 2 keyboard"
  ],
  "fcitx5_exec": "fcitx5",
  "wvkbd_exec": "wvkbd-deskintl",
  "wvkbd_args": ["--bg", "1e1e2e"]
}
```

### Home Manager
For Nix users, there's a Home Manager module in `module.nix`. It's designed to be self-explanatory so please read that file.

```nix
wayland.touchscreen-workarounds.auto-osk = {
  enable = true;
  wvkbdArgs = {
    bg = "1e1e2e";
    fg = "45475a";
    fn = "JetBrainsMono Nerd Font Propo 17";
  };
};
```

## Contributing

This script is a bit opinionated, but I believe this combination covers what most people need. If you want to support more cases, feel free to open a PR, but please keep in mind that I'm not looking to add a bunch of code or heavy dependencies. I consider the functionality pretty much complete as-is.
