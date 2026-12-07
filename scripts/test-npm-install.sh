#!/usr/bin/env bash
set -euo pipefail

tarball=$1
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export HOME="$sandbox/home" XDG_DATA_HOME="$sandbox/data" XDG_CONFIG_HOME="$sandbox/config"
export npm_config_registry=https://registry.npmjs.org
export npm_config_cache="$sandbox/cache"
mkdir -p "$HOME" "$XDG_CONFIG_HOME/pstack-orca" "$sandbox/checkout"
config="$XDG_CONFIG_HOME/pstack-orca/models.json"
echo '{"budget":"small","roles":{}}' > "$config"

# Exercise npm's executable lookup and a clean install from the release artifact.
run_install() {
  npm exec --offline --yes --package="$1" -- pstack-orca install "${@:2}"
}
run_install "$tarball"
shared="$HOME/.agents/skills"
entry="$shared/orca-poteto-mode/SKILL.md"
current="$XDG_DATA_HOME/pstack-orca/current"
test -s "$entry"
test -s "$shared/orca-automate-me/SKILL.md"
grep -F "pstack.py history" "$shared/orca-automate-me/SKILL.md" >/dev/null
test -s "$current/cursor-team-kit/skills/control-ui/SKILL.md"
first=$(readlink "$current")
run_install "$tarball"
test "$(readlink "$current")" = "$first"

# Reproduce an existing checkout installation, then upgrade from another tarball.
tar -xzf "$tarball" -C "$sandbox/checkout" --strip-components=1
claude="$HOME/.claude/skills"
python3 "$sandbox/checkout/orca/pstack.py" install --entrypoints "$claude"
python3 "$sandbox/checkout/orca/pstack.py" bind "$sandbox/AGENTS.md"
cd "$sandbox/checkout"
npm version prerelease --preid=smoke --no-git-tag-version >/dev/null
next=$(npm pack --silent --pack-destination "$sandbox")
run_install "$sandbox/$next" --skills-dir "$claude"
test "$(readlink "$current")" != "$first"
rm -rf "$sandbox/cache" "$sandbox/checkout/orca/.runtime"
test "$entry" -ef "$claude/orca-poteto-mode/SKILL.md"
test "$entry" -ef "$current/orca/.runtime/skills/poteto-mode/SKILL.md"
python3 "$current/orca/pstack.py" bind "$sandbox/AGENTS.md"
grep -F "$(cd "$XDG_DATA_HOME" && pwd -P)/pstack-orca/current/orca/pstack.py" "$sandbox/AGENTS.md" >/dev/null
python3 "$current/orca/pstack.py" defaults >/dev/null
test "$(cat "$config")" = '{"budget":"small","roles":{}}'

# An older version can be selected explicitly. A conflicting entry stays intact.
cd "$sandbox"
mkdir -p "$sandbox/conflict/orca-poteto-mode"
if run_install "$tarball" --skills-dir "$sandbox/conflict"; then exit 1; fi
test ! -L "$sandbox/conflict/orca-poteto-mode"
run_install "$tarball"
test "$(readlink "$current")" = "$first"
