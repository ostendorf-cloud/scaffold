## Layout

| Path | What it holds |
|---|---|
| `cmd/<name>/main.go` | Wires the version and the streams into the commands |
| `internal/cli/` | The commands and their tests |
| `.goreleaser.yaml` | The platforms, the archive names and the signature |
| `scripts/publish_release_assets.py` | Attaches the archives to the draft release and publishes it |

## Releases

1. A merge to `main` opens or updates the release pull request of release-me.
2. The merge of that pull request tags the commit and creates the release as a draft.
3. The job `assets` of `release.yaml` builds the archives, signs the checksums file, attaches them and attests their provenance.
4. The job `publish` makes the release public.
# scaffold:homebrew begin
5. The job `homebrew` writes the formula into `ostendorf-cloud/homebrew-tap`, for a tag without `-`. A failure of this job leaves the release public and the run green.

Before the first release, set `DESCRIPTION` of the task `release:formula` in `Taskfile.yaml` to at most 80 characters, and `DEPENDS_ON` to the formulas that the program needs. Install the GitHub App of the releases on `ostendorf-cloud/homebrew-tap` with write access to contents.
# scaffold:homebrew end

When the job `assets` fails, the release stays a draft. Choose "Re-run failed jobs" in the run.
