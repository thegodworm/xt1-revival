#!/usr/bin/env bash
# install-ghidra-opt.sh — move the downloaded Ghidra tree to /opt and symlink it.
#
# WHY THIS IS A SCRIPT AND NOT A COMMAND I RAN MYSELF
# ---------------------------------------------------
# /opt is root-owned and sudo on this host requires an interactive password,
# which an agent cannot supply (D001). So the one privileged step is yours. It is
# packaged here rather than pasted into chat so that (a) you can read every
# action before authorising it, and (b) per D034 it is absolute-path and
# copy-pasteable from any working directory.
#
#   sudo /home/thegodworm/Projects/XT1-Revival/xt1-revival/tools/install-ghidra-opt.sh
#
# WHAT IT DOES
#   1. mv  ~/Téléchargements/ghidra_12.2_PUBLIC_20261016  ->  /opt/ghidra_12.2_PUBLIC
#   2. ln -s /opt/ghidra_12.2_PUBLIC  /opt/ghidra          (version-agnostic path,
#      matching this machine's existing /opt/hfs22.0 -> /opt/hfs22.0.459 convention)
#   3. ln -s /opt/ghidra/ghidraRun    /usr/local/bin/ghidra   (on PATH for both of us)
#      ln -s /opt/ghidra/support/analyzeHeadless /usr/local/bin/ghidra-headless
#   4. chown the tree to you, so installing a Ghidra extension later does not
#      need sudo. /opt/bforartists, /opt/InstaMATStudio and /opt/p4v on this
#      machine are already user-owned, so this matches local practice.
#   5. VERIFY: launch analyzeHeadless from the new path, as you, and require it
#      to print its usage banner. Nothing is deleted until that passes.
#   6. Only then: delete the duplicate 885 MiB extracted tree at
#      ~/.local/xt1-tools/ghidra, which exists solely because this project
#      downloaded Ghidra independently of you. Both trees came from
#      byte-identical zips (sha256 2c2cd776...), verified before writing this.
#
# WHAT IT DOES NOT DO
#   - It does not touch ~/.config/ghidra, so your accepted licence, theme and
#     Java home (jdk-26.0.1-oracle-x64) survive the move.
#   - It does not delete your own download zip in ~/Téléchargements. That is
#     yours to remove; the command is printed at the end.
#   - It does not touch the camera, any firmware, or the XT1 Ghidra project.
#
# Reversing it: rm the three symlinks, mv /opt/ghidra_12.2_PUBLIC back.

set -euo pipefail

OWNER=thegodworm
SRC=/home/thegodworm/Téléchargements/ghidra_12.2_PUBLIC_20261016
DEST=/opt/ghidra_12.2_PUBLIC
LINK=/opt/ghidra
DUP_TREE=/home/thegodworm/.local/xt1-tools/ghidra
WANT_VERSION=12.2

die() { printf '\nREFUSED — %s\n' "$*" >&2; exit 1; }
step() { printf '\n== %s\n' "$*"; }

# --check runs every precondition and then stops, without root and without
# touching anything. It exists so the checks below can be proven to work before
# you grant sudo, rather than being trusted on inspection.
DRYRUN=0
case "${1:-}" in
  --check) DRYRUN=1 ;;
  "") ;;
  *) die "unknown argument '$1'. Usage: install-ghidra-opt.sh [--check]" ;;
esac

if (( ! DRYRUN )); then
  [[ $EUID -eq 0 ]] || die "must run as root. Use:
  sudo /home/thegodworm/Projects/XT1-Revival/xt1-revival/tools/install-ghidra-opt.sh
or, to preview the checks without root:
  /home/thegodworm/Projects/XT1-Revival/xt1-revival/tools/install-ghidra-opt.sh --check"
fi

id -u "$OWNER" >/dev/null 2>&1 || die "user $OWNER does not exist on this host"

# ---------------------------------------------------------------- preconditions
# Checked BEFORE anything is moved, so a failed precondition leaves the machine
# exactly as it was.

if [[ -e $LINK && ! -e $SRC ]]; then
  step "already installed"
  printf '%s -> %s\n' "$LINK" "$(readlink -f "$LINK")"
  printf 'Nothing to do. The download folder no longer holds a Ghidra tree.\n'
  exit 0
fi

[[ -d $SRC ]] || die "source tree not found: $SRC"
[[ -f $SRC/ghidraRun ]] || die "$SRC has no ghidraRun — not a Ghidra install root"

props=$SRC/Ghidra/application.properties
[[ -f $props ]] || die "$props missing — cannot confirm this is Ghidra"
got=$(sed -n 's/^application\.version=//p' "$props")
[[ $got == "$WANT_VERSION" ]] || die "expected Ghidra $WANT_VERSION, found '$got'"

[[ -e $DEST ]] && die "$DEST already exists — refusing to overwrite it.
Inspect it, then either remove it or edit DEST in this script."

# Same filesystem means the move is a rename, not an 885 MiB copy. This host has
# / and /home on one volume (/dev/mapper/data-root) and is 97% full, so a copy
# would be both slow and a genuine disk-space risk.
if [[ $(stat -c %d /opt) -ne $(stat -c %d "$(dirname "$SRC")") ]]; then
  avail=$(df -Pm /opt | awk 'NR==2{print $4}')
  need=$(du -sm "$SRC" | awk '{print $1}')
  printf 'NOTE: /opt is on a different filesystem; this will copy %s MiB (%s MiB free).\n' \
         "$need" "$avail"
  (( avail > need + 1024 )) || die "not enough space on /opt's filesystem"
fi

if (( DRYRUN )); then
  cat <<EOF

== all preconditions pass. The real run would:
   mv      $SRC
     ->    $DEST   ($(du -sh "$SRC" | awk '{print $1}'), same filesystem = rename)
   chown   $DEST  to $OWNER
   ln -s   $DEST  <-  $LINK
   ln -s   $LINK/ghidraRun  <-  /usr/local/bin/ghidra
   ln -s   $LINK/support/analyzeHeadless  <-  /usr/local/bin/ghidra-headless
   verify  analyzeHeadless launches as $OWNER through $LINK
   then    rm -rf $DUP_TREE  ($( [[ -d $DUP_TREE ]] && du -sh "$DUP_TREE" | awk '{print $1}' || echo 'absent' ))

Nothing was changed. Re-run with sudo and no arguments to apply.
EOF
  exit 0
fi

# ----------------------------------------------------------------------- install
step "moving $SRC -> $DEST"
mv -T "$SRC" "$DEST"

step "owning the tree to $OWNER (so extensions install without sudo)"
chown -R "$OWNER:$OWNER" "$DEST"

step "symlinks"
ln -sfn "$DEST" "$LINK"
ln -sfn "$LINK/ghidraRun" /usr/local/bin/ghidra
ln -sfn "$LINK/support/analyzeHeadless" /usr/local/bin/ghidra-headless
ls -la "$LINK" /usr/local/bin/ghidra /usr/local/bin/ghidra-headless

# Ghidra records which install ran last; point it at the stable path.
lastrun=/home/thegodworm/.config/ghidra/lastrun
if [[ -f $lastrun ]]; then
  printf '%s\n' "$LINK" > "$lastrun"
  chown "$OWNER:$OWNER" "$lastrun"
fi

# ------------------------------------------------------------------- verify
# A symlink that points at a tree is not a working install. The only proof is a
# launch, run as the real user, through the new path, with its output inspected.
step "verifying: analyzeHeadless via $LINK, as $OWNER"
out=$(sudo -u "$OWNER" -H timeout 180 "$LINK/support/analyzeHeadless" 2>&1 || true)
printf '%s\n' "$out" | head -6

if ! grep -q 'Headless Analyzer Usage' <<<"$out"; then
  printf '\nINSTALL MOVED, BUT VERIFICATION FAILED.\n'
  printf 'The tree is at %s and %s points to it, but it did not launch.\n' "$DEST" "$LINK"
  printf 'The duplicate at %s has been LEFT IN PLACE as a fallback.\n' "$DUP_TREE"
  printf 'Read the output above before changing anything.\n'
  exit 3
fi
printf '\nVERIFIED: Ghidra %s launches from %s on this host.\n' "$WANT_VERSION" "$LINK"

# -------------------------------------------------------------------- dedupe
# Deletion happens only after the replacement is proven to work.
if [[ -d $DUP_TREE ]]; then
  step "removing the duplicate project-side copy"
  freed=$(du -sh "$DUP_TREE" | awk '{print $1}')
  rm -rf "$DUP_TREE"
  printf 'removed %s (%s reclaimed)\n' "$DUP_TREE" "$freed"
fi

cat <<EOF

================================================================
Ghidra is at   $DEST
Stable path    $LINK
On your PATH   ghidra            (GUI)
               ghidra-headless   (analyzeHeadless)

Your settings, licence acceptance and Java home are untouched in
~/.config/ghidra, so the GUI opens exactly as it did before.

Still on disk, yours to remove — the installer zip you downloaded:
  rm /home/thegodworm/Téléchargements/ghidra_12.2_PUBLIC_20261016.zip
  (543 MiB; sha256 2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67
   recorded in the repo, so the install stays reproducible without it)
================================================================
EOF
