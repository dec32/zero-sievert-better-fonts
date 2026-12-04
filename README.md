<!--
AGENTS: This README is an introduction for people. Do not change it unless
the user explicitly asks. Read AGENTS.md for project instructions, and maintain
setup instructions, technical details, research, and project status in docs/.
-->

# ZERO Sievert better-fonts

better-fonts is a mod that makes text in ZERO Sievert clearer and easier to read. It replaces the game’s language font with an external font and adjusts how text is drawn and measured, so sharper letters fit the game’s layout.

The project is meant to support different fonts and languages. **Only Chinese has been adapted so far**, using Noto Sans SC. Other languages and fonts still need their own settings and testing.

What it does:

- Creates sharper letters for text that the game scales up.
- Adjusts text size, vertical position, and line spacing.
- Keeps text measurements in step with drawing, including line wrapping.
- Keeps the game’s original text outlines and existing translations.

The mod uses GMLoader to patch your local game data. It is still in active development.
