# Evidarium delivery

| Destination | Release route | Checks |
| --- | --- | --- |
| [Website](https://evidarium.mikhaeelatef.chatgpt.site/) | The private ChatGPT Sites project publishes its approved build to the existing address. | [Live routes and browser journeys](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/public-screening.yml) |
| [Companion and source downloads](https://github.com/mikhaeelatefrizk/evidarium/releases/latest) | A version change on main publishes a GitHub Release after verification. | [Builds, scientific tests, installer, archives and hosted checks](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/verify.yml) |
| [Project overview](https://github.com/mikhaeelatefrizk/evidarium) | Current links track the live guides and latest release. Dated notes describe their original versions. | [English](https://evidarium.mikhaeelatef.chatgpt.site/guide) and [Arabic](https://evidarium.mikhaeelatef.chatgpt.site/guide-ar) |

## Updating a release

1. Prepare the hosted changes in the private project. Keep the hosted package and both guides on the agreed release version. Verify the build and publish from Sites. Keep the previous working version available for recovery. The public repository has no production project identifier or Sites credentials.
2. In the companion, set the matching version in `package.json`, both local guide headings and their capacity tables. Include `docs/release-VERSION.md`. Bootstrap reads the version from the package. Update the frame revision in `tests/public_screening/site_config.py` only when the actual shared assets change.
3. Open a pull request. Verify the hosted pages, languages, asset revisions and all public screening tests. Test the local build on Windows, macOS and Linux and the distribution on a clean Linux runner. Fix failures before merging. An unavailable site blocks publication.
4. On a version bump to main, the release job rebuilds from the tested commit and runs the installer from the extracted ZIP. It checks that main has not moved, publishes the source ZIP, local ZIP and checksums, then downloads and verifies all three. The release job alone gets a write token. It never moves an existing tag.
5. For a website-only update on the same release line, use **Public screening** to recheck immediately. The automatic check runs daily at 04:23 UTC. A trusted external publisher can also dispatch the `evidarium-site-published` event. The workflow accepts no deployment credentials or target URLs from the event. The scheduled check runs independently of Sites.

## Recovery

If the website fails, inspect the named route and check whether the failure is content drift or a network failure. Restore a verified version through Sites if needed. Never use the companion to replace the production workspace.

If the companion build fails, the previous release remains available. After fixing the cause, rerun **Verify research workspace** on main. A pre-existing tag for another commit requires a new version. Keep historical downloads and their checksums intact.

## Local verification

The [browser suite](../tests/public_screening/README.md) uses anonymous profiles with synthetic data. Run `node scripts/check-companion-release.mjs --built` after the framework build to check both binding manifests. Build the companion with `pnpm build:local`. On a clean checkout with the frozen pnpm dependencies, `python scripts/package-local.py` creates the two ZIP files and their SHA-256 manifest under `release-output/`. The packager uses committed source blobs and approved runtime files only.
