# Platform readiness review

Reviewed the manifests, Dockerfiles, TypeScript, styles and browser tests fetched from private main at a07a60c6. This review covers the original interface and platform configuration. The isolated workspace contained no Velodavolite checkout.

## Verified here

- Parsed Compose YAML with PyYAML. Found db, api and web, both referenced Dockerfiles and loopback host port bindings. This establishes file structure only.
- Compared dependencies and devDependencies in the npm lockfile against the root, apps/web and packages/ui manifests. All three matched.
- Source review found an en-GB document, focus-visible styles, a reduced motion rule, a labelled crossover chart and Escape handling for the evidence drawer.

## Blocked checks

- Clean dependency installation stopped before application startup. This environment excludes package registries. In a fresh venv, pip install --no-index -r apps/api/requirements.txt could not find alembic 1.20.1 locally. npm ci --offline --ignore-scripts --no-audit returned ENOTCACHED for undici-types 6.21.0. Neither failure establishes an issue with the published packages.
- docker compose config could not run because Docker is absent. Image builds, database readiness, migrations and stack startup remain unverified.
- Playwright found no installed Chromium, Firefox or WebKit binaries. The system Chromium launcher also failed because /usr/lib/chromium/chromium is absent. No browser, runtime accessibility or screenshot tests passed or failed here.

## Remaining work

1. On a clean runner with approved dependencies, configure a disposable local environment, run make setup, make test, docker compose config --quiet and docker compose up --build --wait. Verify the API and UI respond before running browser tests.
2. Install the matching Playwright browsers and run PW_ALL_BROWSERS=1 make e2e. Keep failures, skipped tests and browser-specific results separate. The existing visual comparison covers only desktop Chromium sign-in. Add stable captures for the decision workspace, clarification and evidence states in each layout.
3. The evidence drawer declares a modal and sets focus on open, but its code lacks focus containment and restoration. Check Tab and Shift+Tab, Escape and return focus to the invoking control. Use a native modal or tested focus manager and rerun keyboard, contrast and automated accessibility checks.
