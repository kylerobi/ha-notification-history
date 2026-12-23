# Working on this repository

Home Assistant custom integration (`custom_components/notification_history/`) that records persistent notifications and shows them in a sidebar page and a dashboard card. Needs Home Assistant 2026.12 or newer. See README.md for setup and behaviour.

- `manager.py` records and stores the history, `websocket.py` serves it, and `frontend/notification-history.js` is the page and card (plain JavaScript, no build step).
- Everything in this repository is for its users: neutral wording, no personal details, and made-up notifications in screenshots.
- The version is in both `manifest.json` and `const.py`. Browsers cache the JavaScript by that version. `scripts/publish.sh` updates both, so don't change them by hand.

## Betas

- Pushing to the `beta` branch publishes a GitHub pre-release, numbered as the next patch version plus the commit count, such as `0.1.1b24`. People get betas by choosing **Include pre-releases** for the integration in Home Assistant's Marketplace. Ask the maintainer before pushing `beta`.
- Open the pull request into `main` once the maintainer says the beta works. Changes that only touch docs can go straight to a pull request.

## Releases

- Ask the maintainer before every release, then run it from the latest `main`:
  `gh api -X POST repos/kylerobi/ha-notification-history/actions/workflows/publish.yml/dispatches -f ref=main -f 'inputs[release_version]=X.Y.Z' -f 'inputs[changelog]=What changed, for people updating'`
  (or Actions > Publish > Run workflow on `main`).
- Versions below 1.0.0 are early versions, published as normal releases so they can be installed. When 1.0.0 is published, the workflow marks every 0.x release as a pre-release. It repeats that check on every later publish.
- A version can't be reused. If a release goes wrong, publish the next one.

## Changelogs

Written for people deciding whether to update: what changed, in plain words. Left blank, it lists the commits that changed `custom_components/`. A commit can carry its own text in a `Changelog: ...` line; `Changelog: none` leaves it out.
