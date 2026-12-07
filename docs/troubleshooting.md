# Troubleshooting

## `command not found: amazon-photos-dl`

Run the launcher with `./` from inside the project folder:

```bash
cd ~/amazon-photos-dl
./amazon-photos-dl -u you@example.com --dry-run
```

If `./amazon-photos-dl` says `no such file or directory`, the installer hasn't been run yet, so run `./install.sh`. To run it without `./`, see [Run it from anywhere](usage.md#run-it-from-anywhere).

## "Operation not permitted" on macOS

You may see messages like these:

```
shell-init: error retrieving current directory: getcwd: cannot access parent directories: Operation not permitted
bash: ./amazon-photos-dl: Operation not permitted
```

macOS privacy controls are blocking Terminal from a protected folder (Downloads, Desktop or Documents). To fix it:

1. Open **System Settings → Privacy & Security → Files & Folders**, find **Terminal** (or iTerm, etc.) and turn on **Downloads Folder**, plus the folder you cloned into if that's Desktop or Documents. If Terminal isn't listed, add it under **Full Disk Access**.
2. **Quit Terminal completely (⌘Q)** and reopen it. The change doesn't apply to windows that are already open.
3. If you downloaded a zip rather than using `git clone`, clear the quarantine flag:
   ```bash
   xattr -dr com.apple.quarantine ~/amazon-photos-dl
   ```

Cloning into your home folder (`~/amazon-photos-dl`) avoids the protected folders entirely. The tool still needs Downloads access to save photos there, unless you use `--dest` to save somewhere else.

## Signed in, but nothing happens

- **Wait a few seconds:** the tool continues once your photos page has loaded. Every 20 seconds it prints `Still waiting for sign-in… browser is on <page>` so you can see what it's seeing.
- **Press Enter** in Terminal once your photos are visible. The tool then continues, or tells you which Amazon cookies are missing.
- **Check for an extra security step:** if Amazon shows an extra page such as "Approve the notification" or a passkey prompt, complete it.
- **Check the region:** if the cookies are reported missing even though you're signed in, your account may be on a different Amazon site. Try `--region com`.

Versions before 1.1.0 had a bug where sign-in was never detected. Update with `git pull` and then run `./install.sh`.

## The browser window doesn't appear

- It may have opened behind Terminal. Look for the Chromium icon in the Dock.
- On Linux, a desktop session is required. Over SSH, use `--cookies` (see [usage](usage.md#headless-linux-servers---cookies)).
- Re-run `./install.sh` to reinstall Chromium. On Linux, also run `sudo ./.venv/bin/python -m playwright install-deps chromium`.

## `Amazon refused the request (401/403)` (exit code 2)

The session expired or was signed out, often during a very long download. Run the same command again and sign in. It resumes where it stopped.

## `already holds photos from a different Amazon account` (exit code 3)

The download folder belongs to another account. Use a different `--dest` for this account. If the folder really is yours and you want to start over, delete `.amazon-photos-dl.sqlite` inside it.

## `HTTP 429, backing off`

Amazon is rate-limiting you. The tool waits and retries automatically. If it happens constantly, lower `--workers` (for example to `3`).

## `Checksum mismatch`

The downloaded file didn't match Amazon's MD5, usually because the network was interrupted. The bad file is discarded and listed in `failed.txt`. Run the command again to retry it.

## `Warning: listed X of Y reported items`

Amazon reported more items than the tool could list. This is usually because items were uploaded or deleted during the run. Run the command again: only missing items are fetched. If the gap persists, please [open an issue](https://github.com/Adathancyber/amazon-photos-dl/issues) with the numbers. Don't include personal details.

## It used to work and now everything fails

Amazon may have changed its private web API. Check the [issues page](https://github.com/Adathancyber/amazon-photos-dl/issues) and open one if nobody has reported it yet.
