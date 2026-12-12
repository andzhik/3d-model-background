# Project guidance

The active scene is `landscape/flyover.blend`. See `landscape/README.md` for
playback, camera controls, rebuild instructions and verification commands.
Preserve `images/yoga-lemur.png` as the visual reference and poster.

Build Blender assets deterministically from the Python in `landscape/model/`.
Keep composition, lighting, camera movement and the lemur rig unchanged unless
the task calls for changes. Save manual edits separately before rebuilding.

Run `model/check_flyover.py` in Blender after scene changes. Inspect relevant
renders for visual changes and explain what each check covers.

If browser testing fails, pause, report the error, and fix it with the user.
Do not give up or claim browser verification.

If Git is missing or unusable, let the user fix it; do not change global Git
configuration. GitHub `origin` exists, but only push or open a PR when asked.

# Rules
- Generate commit message for meaningful changes
