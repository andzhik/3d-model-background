# Project guidance

The active scene is `landscape/flyover.blend`. See `landscape/README.md` for
playback, camera controls, rebuild instructions and verification commands.
Preserve `images/yoga-lemur.png` as the visual reference and poster.

For landmark work, read `landscape/landmark-guide.md` first. It says which files
to open, how animated loops work and which limits apply. Don't read
`landscape/reviews`, and open tests only when one fails or needs changing.

Use the Blender CLI by default. It runs jobs in parallel, keeps output short and
leaves the open Blender session alone.

- Run `npm run verify -- <site> --quick` while iterating and
  `npm run verify -- <site>` once before finishing. For one-off scripts and
  renders, see `landscape/README.md` for the executable path.
- Use MCP (server `blender`) only when the user wants to work in their open
  Blender session, such as inspecting a selection or trying a live edit.
  Check `get_blendfile_summary_path_info` first to confirm the open file and
  any unsaved changes. If the bridge is offline or another scene is open,
  use the CLI to work on the saved flyover without disturbing that session.

Build Blender assets deterministically from the Python in `landscape/model/`.
Reproduce lasting changes from live sessions in those scripts.
Keep composition, lighting, camera movement and the lemur rig unchanged unless
the task calls for changes. Save manual edits separately before rebuilding.

The full `npm run verify` includes `model/check_flyover.py`. Inspect relevant
renders for visual changes and explain what each check covers.

If browser testing fails, pause, report the error, and fix it with the user.
Do not give up or claim browser verification.

If Git is missing or unusable, let the user fix it; do not change global Git
configuration. GitHub `origin` exists, but only push or open a PR when asked.

# Rules
- Use the GitHub CLI (`gh`) for all GitHub operations. Use `gh api` when
  there is no dedicated `gh` command.
- Generate commit message for meaningful changes
