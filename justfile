set dotenv-load := true
set shell := ["sh", "-cu"]

system_python := if os() == "windows" { "python" } else { "python3" }
python := if os() == "windows" { ".venv/Scripts/python.exe" } else { ".venv/bin/python" }

# Prepare the build and test environment, independently of research/.
setup:
    {{system_python}} -m venv .venv
    {{python}} -m pip install -r requirements.txt

# Run regressions, build, and verify with isolated GMLoader; never launch the game.
test:
    {{python}} -m unittest discover -s tests -v
    {{python}} tools/build.py
    {{python}} tests/check_gmloader.py

# Prepare fonts, calculate profiles, and build the release tree and ZIP.
build:
    {{python}} tools/build.py

# Remove build/research caches; keep environments, dist and recovery backups.
clean:
    {{system_python}} tools/clean.py

# Build a dated development release; GitHub creates its v-prefixed tag.
release target="github":
    {{python}} tools/release.py "{{target}}"

# Build, install, and recompile with GMLoader without launching the game.
# Steam is detected automatically; GAME_DIR is an optional override.
install: build
    {{python}} tools/install.py

# Remove files recorded by the last installation without requiring a build.
uninstall:
    {{system_python}} tools/uninstall.py
