set dotenv-load := true
set shell := ["sh", "-cu"]

python := if os() == "windows" { "python" } else { "python3" }

# Build the GMLoader release tree.
build:
    {{python}} tools/build.py

# Build and copy the package into the local ZERO Sievert directory.
# Set ZS_GAME_DIR in .env or the environment before running this command.
install: build
    {{python}} tools/install.py
