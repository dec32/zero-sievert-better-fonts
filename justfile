set dotenv-load := true
set shell := ["sh", "-cu"]

system_python := if os() == "windows" { "python" } else { "python3" }
python := if os() == "windows" { ".venv/Scripts/python.exe" } else { ".venv/bin/python" }

# Prepare the build and test environment, independently of research/.
setup:
    {{system_python}} -m venv .venv
    {{python}} -m pip install -r requirements.txt

# Check Python lint and JavaScript syntax; C#/GML compile as part of test.
lint:
    {{python}} -m ruff check tools tests font_recipe.py
    node --check tests/support/sdf_runtime.js
    node --check tests/support/outline_control_flow.js

# Run regressions, build, and verify with isolated GMLoader; never launch the game.
test:
    {{python}} -m unittest discover -s tests -v
    {{python}} tools/build.py
    {{python}} tests/check_gmloader.py

# Prepare fonts, calculate profiles, and build the release tree and ZIP.
build:
    {{python}} tools/build.py

# Build, install, and recompile with GMLoader without launching the game.
# Steam is detected automatically; ZS_GAME_DIR is an optional override.
install: build
    {{python}} tools/install.py

# Remove files recorded by the last installation without requiring a build.
uninstall:
    {{system_python}} tools/uninstall.py
