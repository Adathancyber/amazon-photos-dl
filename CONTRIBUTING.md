# Contributing

Thanks for helping. Bug reports, fixes and documentation improvements are all welcome.

## Development setup

```bash
git clone https://github.com/Adathancyber/amazon-photos-dl.git
cd amazon-photos-dl
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/python -m playwright install chromium   # only needed to try a real sign-in
```

## Running tests

```bash
.venv/bin/python -m pytest -q
```

The tests run against a local mock of the Amazon Photos endpoints (see `tests/test_mock.py`), so no Amazon account is needed. The same tests run in CI on macOS and Ubuntu with Python 3.9 and 3.13.

## Making changes

- Keep the tool a single readable file (`amazon_photos_dl.py`) unless there's a strong reason to split it.
- Add or update tests for any behaviour change. If you change how Amazon endpoints are called, update the mock server too.
- Update `CHANGELOG.md` under an `Unreleased` heading, plus the docs in `docs/` if behaviour or options change.
- **Never** commit real cookies, account details, screenshots of people's photos, or `.sqlite` files from a real run.

## Reporting Amazon API changes

If downloads suddenly break, please open an issue with:

- the tool version (`./amazon-photos-dl --version`)
- your region (`--region`)
- the error output, with any e-mail addresses, cookie values and file names removed
