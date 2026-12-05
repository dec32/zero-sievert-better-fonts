set dotenv-load := true
set shell := ["sh", "-cu"]

system_python := if os() == "windows" { "python" } else { "python3" }
python := if os() == "windows" { "research/.venv/Scripts/python.exe" } else { "research/.venv/bin/python" }

# Create the shared environment for development, tests and research.
setup:
    {{system_python}} -m venv research/.venv
    {{python}} -m pip install -r research/requirements.txt

# Run the offline regression suite.
test:
    {{python}} -m unittest discover -s tests -v

# Prepare fonts, calculate profiles, and build the release tree and ZIP.
build:
    {{python}} tools/build.py

# Build and copy the package into the local ZERO Sievert directory.
# Steam is detected automatically; ZS_GAME_DIR is an optional override.
install: build
    {{python}} tools/install.py

# Remove files recorded by the last installation without requiring a build.
uninstall:
    {{system_python}} tools/uninstall.py
