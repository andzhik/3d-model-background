# Project guidance

The active scene is `landscape/flyover.blend`. See `landscape/README.md` for
playback, camera controls, rebuild instructions and verification commands.
Preserve `images/yoga-lemur.png` as the visual reference and poster.

Both the Blender CLI and Blender Lab MCP (Codex server `blender`) are available.
Choose the workflow that fits the task.

- Use the CLI for scripted builds, checks, batch renders and Three.js exports.
  See `landscape/README.md` for the executable path and commands.
- Use MCP for live scene inspection, viewport feedback and interactive edits.
  Check `get_blendfile_summary_path_info` first to confirm the open file and
  any unsaved changes. If the bridge is offline or another scene is open,
  use the CLI to work on the saved flyover without disturbing that session.

Build Blender assets deterministically from the Python in `landscape/model/`.
Reproduce lasting changes from live sessions in those scripts.
Keep composition, lighting, camera movement and the lemur rig unchanged unless
the task calls for changes. Save manual edits separately before rebuilding.

Run `model/check_flyover.py` in Blender after scene changes. Inspect relevant
renders for visual changes and explain what each check covers.

If browser testing fails, pause, report the error, and fix it with the user.
Do not give up or claim browser verification.

If Git is missing or unusable, let the user fix it; do not change global Git
configuration. GitHub `origin` exists, but only push or open a PR when asked.

# Rules
- Use the GitHub CLI (`gh`) for all GitHub operations. Use `gh api` when
  there is no dedicated `gh` command.
- Generate commit message for meaningful changes
