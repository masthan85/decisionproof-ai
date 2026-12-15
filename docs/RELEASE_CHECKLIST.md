# Release checklist

Done in the build environment:

- [x] Backend tests pass on SQLite and PostgreSQL (58/58)
- [x] Browser tests pass in Chromium at desktop, tablet and mobile sizes (6/6)
- [x] Evaluation run and results recorded
- [x] No credentials, keys or private data in the repository; `.env` ignored
- [x] All demo organisations and documents labelled synthetic
- [x] No code or assets from the private design system

For the author before making the repository public:

- [ ] Confirm the licence (MIT is a placeholder choice)
- [ ] Run `git log` and a secret scanner over the full history before the first push
- [ ] Add Future AGI keys, run the demo and evaluation, save platform screenshots
- [ ] Optionally run the language-model baseline with a key
- [ ] Run Playwright in Firefox and WebKit (`npx playwright install && PW_ALL_BROWSERS=1 npx playwright test`)
- [ ] Run `docker compose up --build` once
- [ ] Record the video from `DEMO_SCRIPT.md`
- [ ] Submit before 7 January 2027, 11:59 PM IST (6:29 PM London)
