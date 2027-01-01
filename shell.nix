# Run `nix-shell` in this folder to get LibreLane 3.0.9 with OpenROAD, Yosys
# and everything else it needs. No Docker.
let
  librelane = builtins.getFlake "github:librelane/librelane/4eccba312aff517e52cd9068bf86623a868e27c1";
  pkgs = librelane.legacyPackages.${builtins.currentSystem};
in
pkgs.librelane-shell.override {
  # Used to turn the .map files into PNGs
  extra-python-packages = ps: with ps; [ numpy pandas matplotlib ];
}
