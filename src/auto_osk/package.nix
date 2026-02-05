{
  lib,
  writers,
  python3Packages,
}:

writers.writePython3Bin "auto_osk" {
  libraries = with python3Packages; [ pyudev ];
  flakeIgnore = [
    "E501"
    "W503"
  ];
} ./auto_osk.py
