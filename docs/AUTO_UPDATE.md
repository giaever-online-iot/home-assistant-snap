# Automated Update Workflow

This repository includes an automated workflow that monitors the [Home Assistant Core repository](https://github.com/home-assistant/core) for new releases and automatically updates the snap.

## How It Works

The workflow (`.github/workflows/auto-update.yml`) performs the following steps:

1. **Check for New Releases** (every Friday at 23:00 UTC)
   - Fetches the latest tags from home-assistant/core
   - Filters out beta versions (tags ending in `b<number>`)
   - Compares with the current version in `snap/snapcraft.yaml`
   - Checks if a PR already exists for the new version

2. **Build and Test** (only if new version found and no PR exists)
   - Updates the `version` field in `snapcraft.yaml`
   - Downloads the matching Home Assistant wheel and applies the snap patches in order to a disposable copy
   - If a patch conflicts, invokes Copilot CLI to repair the existing patches, then checks the changed files, reapplies the patches to a fresh copy, and runs snap behavior checks
   - Builds the snap with Snapcraft and LXD, and reviews it with `review-tools.snap-review`
   - Uploads the built snap as an artifact (available for 30 days)

3. **Create Pull Request**
   - Creates a pull request with the version update and build results
   - Assigns the PR to the repository owner for review
   - Adds labels: `auto-update` and `version-update`
   - Includes links to the built snap artifact

## Manual Trigger

You can manually trigger the workflow for a specific version:

```bash
# Using GitHub CLI
gh workflow run auto-update.yml -f tag=2025.11.1

# Or through the GitHub UI
# Actions → Auto Update from Home Assistant Core → Run workflow
```

## Pull Request Review Process

When a new version is found, the workflow builds the snap and creates a pull request for manual review. The PR includes:

- **Version update** in `snapcraft.yaml`
- **Build status** showing the snap was successfully built and tested
- **Build artifact** attached to the workflow run (downloadable snap file, retained for 30 days)
- **Links** to Home Assistant release notes and workflow run
- **Review checklist** to help with the review process
- **Labels**: `auto-update` and `version-update`

The snap is built and tested **before** the PR is created, ensuring only successful builds result in a PR.

### Reviewing a PR

1. **Check the PR details**: Review the version number and changelog link
2. **Verify build passed**: The snap was already built and tested in the workflow
3. **Download and test** (optional): Download the pre-built snap artifact from the workflow run
4. **Review the changes**: Verify the version and carefully review any agent-repaired patches, including their snap-specific behavior
5. **Check for breaking changes**: Review Home Assistant's release notes
6. **Merge when ready**: Merge the PR to accept the update

Note: The snap build and review already completed successfully before the PR was created.

### After Merging

After merging the PR:

1. **Optional**: Create a GitHub release manually:
   ```bash
   gh release create 2025.11.1 --title "Home Assistant 2025.11.1" --notes "See [Home Assistant Release Notes](https://github.com/home-assistant/core/releases/tag/2025.11.1)"
   ```

2. **Build for snap store** (if you publish to snap store):
   ```bash
   snapcraft
   snapcraft upload home-assistant-snap_*.snap --release=stable
   ```

3. **Update channels** as needed for major version changes

## Workflow Configuration

### Schedule

The workflow runs every Friday at 23:00 UTC. You can adjust this in the workflow file:

```yaml
schedule:
  - cron: '0 23 * * 5'  # Friday at 23:00 UTC
```

### Duplicate PR Prevention

The workflow checks if a PR already exists for a version before building:
- If a PR for the version already exists, the workflow skips building and PR creation
- This prevents duplicate PRs and wasted CI resources
- You can see existing PRs in the workflow logs

### Filtering Beta Versions

The workflow filters out beta versions using this pattern:

```bash
grep -E '^[0-9]+\.[0-9]+\.[0-9]+$'
```

This matches only stable versions like `2025.11.1` and excludes beta versions like `2025.11.0b1`.

## Requirements

For the workflow to work properly, ensure:

1. **Repository Secrets**: The workflow uses `GITHUB_TOKEN` (automatically provided).
2. **Permissions**: The workflow requests `contents`, `pull-requests`, `issues`, and `copilot-requests` write permissions. Enable GitHub Actions pull request creation in repository settings.
3. **Copilot CLI**: Patch repair requires access to Copilot CLI billed to the organization and a policy that permits its use from GitHub Actions. Copilot is only invoked on a patch conflict; no personal access token is required when the policy permits the workflow token.

If the wheel cannot be downloaded, a patch is malformed, Copilot is unavailable, the repair changes unauthorized files, or validation fails, the workflow fails without creating a PR. Automated checks and a successful build do not replace human review of repaired patches.

## Testing Workflow

The snap build and testing happens **within the auto-update workflow**, not in a separate workflow:
- No need to wait for a separate `test-snap-can-build` workflow
- The snap is built, reviewed, and uploaded as an artifact before the PR is created
- PR is only created if the build succeeds

This approach uses `GITHUB_TOKEN` and doesn't require additional Personal Access Tokens.

## Monitoring

To monitor the workflow:

1. **GitHub Actions Tab**: Check the workflow runs and build logs
2. **Pull Requests**: Workflow creates PRs automatically when builds succeed
3. **Artifacts**: Download built snaps from successful workflow runs

## Version Channels

Remember that Home Assistant uses major version channels. After a successful automated build, you may want to:

1. Update the snap store channel information
2. Notify users about the new version
3. Test thoroughly before promoting to stable channels

## Related Files

- `.github/workflows/auto-update.yml` - Main workflow
- `.github/scripts/check_patches.py` - Patch preflight and validation
- `snap/snapcraft.yaml` - Snap configuration
