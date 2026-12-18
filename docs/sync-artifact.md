# Keeping the claude.ai artifact in sync

The GitHub workflow **Refresh data** rebuilds `web/data/` on the 1st and 15th of each month. A scheduled Claude task runs on the **2nd and 16th**. It republishes the private claude.ai artifact from the same files, so both copies show the same data.

- Artifact slug: `ARTIFACT_SLUG`
- Artifact title: RouteAtlas

## What the scheduled session does

1. Attach the repository `mks9467/routeatlas` with `add_repo` (read access is enough).
2. Clone it as `add_repo` instructs.
3. Read this file to get the artifact slug.
4. Call `get_artifact` with the slug to learn the live version and who it is shared with.
5. Compare the live `data/meta.json` with the repository's `web/data/meta.json`, using `read_file` on the artifact when it's available.
   - If the `version` fields match, stop and report "already up to date".
6. Call `list_files` on the artifact.
7. Republish with `publish_files`:
   - `slug` = the slug above, `base_version` = the live version, `mode` = `"replace"`.
   - Pass `shared_live` exactly as `get_artifact` reported, when it isn't `owner`.
   - Send every file under `web/` **except** `web/tests/**`, each served at its path relative to `web/` (for example `web/js/main.js` is served as `js/main.js`, and `web/index.html` as `index.html`).
8. Report the new version and how many routes `web/data/meta.json` lists (`counts.routes`).

If a step fails, report what failed. The owner can ask Claude to "republish RouteAtlas" by hand.
