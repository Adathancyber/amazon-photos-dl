# Usage guide

All commands are run from inside the `amazon-photos-dl` folder.

## Everyday use

```bash
# Preview first: signs in and lists what would be downloaded
./amazon-photos-dl -u you@example.com --dry-run

# Download everything to ~/Downloads/Amazon Photos
./amazon-photos-dl -u you@example.com

# Not sure of the e-mail? Leave it out and you'll be asked
./amazon-photos-dl
```

Run the same command again later to fetch only photos added since last time.

## Choosing where files go

```bash
./amazon-photos-dl -u you@example.com --dest "/Volumes/Backup Drive/Amazon Photos"
./amazon-photos-dl -u you@example.com --layout flat     # no YYYY/MM folders
```

Each download folder is tied to one Amazon account. If two people share one computer login, give each of them their own `--dest`:

```bash
./amazon-photos-dl -u me@example.com
./amazon-photos-dl -u partner@example.com --dest "~/Downloads/Amazon Photos - Partner"
```

## Photos or videos only

```bash
./amazon-photos-dl -u you@example.com --only photos
./amazon-photos-dl -u you@example.com --only videos
```

`--only` changes what is *fetched*, not what is remembered. Running `--only photos` and then a full run later will add the videos without re-downloading the photos.

## Accounts on other Amazon sites

The default is amazon.co.uk. If you use Amazon on a different country site, pass `--region`:

```bash
./amazon-photos-dl -u you@example.com --region com   # amazon.com (US)
./amazon-photos-dl -u you@example.com --region de    # amazon.de
```

## Speed

The default is 6 parallel downloads. A fast connection can use more. If you see `HTTP 429` (rate limiting) messages, use fewer:

```bash
./amazon-photos-dl -u you@example.com --workers 12
```

## Run it from anywhere

The launcher must be run as `./amazon-photos-dl` from the project folder. To type just `amazon-photos-dl` from any folder, add an alias (adjust the path to where you cloned it):

```bash
echo 'alias amazon-photos-dl="$HOME/amazon-photos-dl/amazon-photos-dl"' >> ~/.zshrc
source ~/.zshrc
```

On Linux with bash, use `~/.bashrc` instead of `~/.zshrc`.

## Headless Linux servers (`--cookies`)

A server with no screen can't show the sign-in window. Sign in on a desktop machine instead, export your Amazon cookies, then copy the file to the server:

1. In a desktop browser, sign in to amazon.co.uk (or your region) and open Amazon Photos.
2. Export the cookies with a cookie-export browser extension, in either the JSON or the Netscape `cookies.txt` format. The required cookies are `session-id`, `ubid-…` and `at-…`.
3. Copy the file to the server and run:

```bash
./amazon-photos-dl --cookies cookies.json --dest /srv/backups/amazon-photos
```

The cookie file grants access to the account: treat it like a password, and delete it when you're done.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success: everything downloaded or already present |
| 1 | Finished, but some files failed (listed in `failed.txt`); re-run to retry |
| 2 | Amazon rejected the session (expired or signed out); run again to sign in |
| 3 | The download folder belongs to a different Amazon account |
| 130 | Interrupted with Ctrl-C; re-run to resume |

## Files the tool creates

| File | Purpose |
|---|---|
| `<dest>/.amazon-photos-dl.sqlite` | Resume database: which items are downloaded, and which account owns the folder. Delete it to force a full re-download |
| `<dest>/failed.txt` | Items that failed in the last run, if any |
| `*.part` | Temporary files while downloading. Leftovers from a crash are safe to delete |
