# Security policy

## Reporting a vulnerability

Please **don't** open a public issue for security problems. Use GitHub's private vulnerability reporting instead: open the **Security** tab of this repository and choose **Report a vulnerability**. You should get a response within 7 days.

## Security model

| Asset | How it's protected |
|---|---|
| Amazon password and 2-step codes | Entered only into Amazon's own page in a real browser. The tool never receives them |
| Session cookies | Held only in process memory for the length of the run. Never written to disk |
| Browser profile | Created in a private (`0700`) temporary directory and deleted in a `finally` block after sign-in |
| Downloaded photos | Written to a `0700` folder. The folder is bound to one Amazon `ownerId` so libraries can't be mixed |
| Network | HTTPS only, to Amazon's own domains. There is no telemetry and no third-party service |

### Known limitations

- **`--cookies` files** grant full access to the Amazon account. Store them securely and delete them after use.
- **Process memory:** anyone with access to your user account while the tool runs could read its memory. Run it under your own OS account.
- **Supply chain:** the tool depends on `requests` and `playwright` from PyPI, plus the Chromium build Playwright downloads. Use `requirements.txt` with your own pinning or hash-checking if you need stronger guarantees.

## Supported versions

Only the latest release gets fixes.
