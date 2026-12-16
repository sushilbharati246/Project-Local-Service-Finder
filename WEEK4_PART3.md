# US 10.2 — Part 3: saved language and loading performance

Apply this update to the existing FlaskApp-OOP folder after Part 2. Commit or back up your current changes before extracting. This ZIP contains only changed/new files and no credentials, database exports, or local session keys. If teammates changed the same files, review and integrate rather than blindly replacing their changes.

## Changes
- English/Nepali preference uses a separate HTTP-only, SameSite=Lax cookie with a one-year lifetime, independent of login. It is browser-specific and retained after logout, reopening the browser and restarting Flask. Clearing cookies, expiry, private browsing or another browser can reset the preference. HTTPS uses the configured secure-cookie setting.
- CSS and JS URLs use content hashes computed on app startup; matching assets can be reused by the browser. Restart Flask when editing static files. HTML and authenticated data remain uncached.
- Images in lists and portfolio/documents load lazily; profile hero decoding is asynchronous.
- Booking notification polling starts after three seconds, pauses when the tab is hidden, resumes when visible and avoids overlapping calls. Polling queries retrieve only booking ID, status and decline reason with the same user ownership constraints. No schema changes.

## Local verification
1. Activate your existing environment and set the MySQL password as an environment variable if necessary. Run `python run.py`.
2. In Settings select Nepali and save. Close the browser entirely, reopen the same browser profile and URL, and confirm Nepali is retained. Restart Flask and repeat. Log out and verify language is retained while protected pages require login. Switch to English and repeat.
3. Check customer and provider booking status updates and the notification count, including switching tabs. Test admin verification and provider lists and profiles. Check phone, tablet and desktop layouts.
4. Run `python -m unittest test_language test_performance test_auth_session test_week3 -v` with Flask stopped (these route tests mock MySQL).
5. Measure actual page loading in Chrome DevTools > Network. For login, provider list, provider profile and dashboards, use a representative data set and normal network conditions. Record the Load time in five separate navigations per page, both with cache disabled (cold) and enabled (repeat). In Console after the load event, `Math.round(performance.getEntriesByType('navigation')[0].loadEventEnd)` reports navigation load milliseconds. Target under 2000 ms; record failures and investigate slow requests. Do not count a fixture-only rendering as a real loading measurement. No live Flask/MySQL timing was verified in the build environment.

## Git
Use the current suprimrawat2 branch. Review `git status` and `git diff`, stage only intended files, commit, and push. Merge after team review and retest main. No new packages or SQL migration required.
