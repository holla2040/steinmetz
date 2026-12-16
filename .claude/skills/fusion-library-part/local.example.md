# Local settings for fusion-library-part

Copy this file to `~/.claude/fusion-library-part.local.md` in your home folder and fill in your own values. It stays outside the repo.

| Setting | Value |
|---|---|
| Test project | `tmp` |
| 3D model folder | `<project>/<folder>/<folder>` |
| Test point | library `<library>`, device set `<device set>`, device `<device>` |
| Board maker limits | `<path to your board maker's limits file>` |

Without `Board maker limits` the skill warns you and uses Fusion's default design rules. To use your manufacturer's limits, have your agent create a limits file from their published specifications (see "Creating a limits file" in `SKILL.md`). `docs/jlcpcb-limits.md` is for JLCPCB only.
