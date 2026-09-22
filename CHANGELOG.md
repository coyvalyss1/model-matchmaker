# Changelog

All notable changes to Model Matchmaker will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Codex support.** `hooks/codex-model-advisor.py` is a `UserPromptSubmit` hook
  that classifies prompts into five tiers (frontier, complex, balanced, fast,
  simple) and blocks with a `/model` recommendation when the active model
  doesn't match.
- `codex-config.json` — user-editable tier-to-model mapping, overridable via
  `CODEX_MODEL_ROUTING_CONFIG`.
- `mm:keep` one-prompt override for Codex. Codex reserves `!` for its own input
  handling, so `!` remains the Cursor and Claude Code override but is not the
  Codex one.
- `tests/` — 16 tests covering classification, hook block/allow protocol,
  override handling, and fail-open behavior on malformed input.

### Changed

- README now documents all three clients; the tagline no longer describes the
  tool as Cursor + Claude Code only.
- `.gitignore` now excludes Codex runtime artifacts (`routing.ndjson`,
  `session-state.json`, `settings.json`, `state/`) so local routing logs can't
  be committed from a clone.

## [1.2.0] - 2026-04-05

### Added
- Auto-switch: automatic model switching via keyboard automation
- Toggle command: `~/.cursor/hooks/toggle-auto-switch.sh on|off`
- Terminal-based keyboard automation for Cmd+/ interaction
- Automatic message resubmission after model switch

### Fixed
- Focus stealing during auto-switch activation
- Timing reliability for model dropdown interaction
- Keystroke simulation improvements (switched from key codes to direct keystrokes)
- Terminal window close timing to prevent focus issues

### Changed
- Character typing speed: 0.05s → 0.15s between keystrokes for better reliability
- Removed unnecessary Down arrow navigation
- Simplified activation flow to prevent focus conflicts

## [1.0.0] - 2026-03-XX

### Added
- Initial release
- Prompt classification (Haiku/Sonnet/Opus)
- Step-down/step-up recommendations
- Override with `!` prefix
- Local hook integration for Cursor and Claude Code
