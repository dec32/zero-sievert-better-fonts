set dotenv-load := true
set shell := ["sh", "-cu"]

python := if os() == "windows" { "python" } else { "python3" }

# Prepare fonts, calculate profiles, and build the GMLoader release tree.
build:
    {{python}} tools/build.py

# Build and copy the package into the local ZERO Sievert directory.
# Steam is detected automatically; ZS_GAME_DIR is an optional override.
install: build
    {{python}} tools/install.py

# Remove files recorded by the last installation without requiring a build.
uninstall:
    {{python}} tools/uninstall.py
