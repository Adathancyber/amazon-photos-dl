# How it works

`amazon_photos_dl.py` is a single, dependency-light Python script (`requests` and `playwright`). It runs in four stages.

```
 ┌──────────────┐   cookies    ┌──────────────┐  node list  ┌──────────────┐  files  ┌──────────┐
 │ 1. Sign-in   │ ───────────▶ │ 2. Listing   │ ──────────▶ │ 3. Download  │ ──────▶ │ 4. Disk  │
 │ (Playwright) │  (memory)    │ /search API  │             │ thread pool  │         │ + SQLite │
 └──────────────┘              └──────────────┘             └──────────────┘         └──────────┘
```

## 1. Sign-in

Amazon login can't be scripted reliably, because of CAPTCHAs, 2-step verification, passkeys and device approvals. And a tool shouldn't handle people's passwords anyway. So the tool works like this:

1. It creates a temporary, `0700` browser profile directory.
2. It launches a visible Chromium window with that profile, open at `https://www.amazon.<tld>/photos/all`. Amazon redirects to its sign-in page, and the tool pre-fills the e-mail if one was given.
3. It polls until **both** of these are true:
   - an open tab is on a `/photos` page (not `/ap/` or `/ax/` sign-in pages), and
   - the `session-id`, `ubid-*` and `at-*` cookies for that Amazon domain exist.

   The polling uses Playwright's own `wait_for_timeout`, not `time.sleep`, because Playwright's sync API only processes browser events (like navigation) while you are calling into it. As a fallback, pressing Enter accepts the session as soon as the cookies exist.
4. It reads the cookies, closes the browser and deletes the profile directory, in a `finally` block so this also happens on errors.

The cookies only ever exist in process memory.

## 2. Listing

The tool calls the same private endpoints that the Amazon Photos web app uses:

| Endpoint | Use |
|---|---|
| `GET /drive/v1/search` | List media (`filters=type:(PHOTOS OR VIDEOS)`, `searchContext=customer`, `limit=200`, `offset=n`) |
| `GET /drive/v1/nodes/{id}/contentRedirection` | Redirects to the original file (`querySuffix=?download=true`, `ownerId=…`) |

Every request carries the session cookies plus an `x-amzn-sessionid` header.

`searchContext=customer` limits results to the signed-in customer's own uploads. Family Vault items shared by other people are excluded.

**Large libraries:** deep offsets in the search service are capped. If a query reports more than `OFFSET_CAP` (9,000) items, the tool splits the query by `createdDate` range, recursively halving the window until each piece is small enough to page through, then de-duplicates by node ID.

## 3. Download

- A thread pool (default 6 workers) downloads files while listing continues. The queue is bounded so memory stays flat for huge libraries.
- Each file streams to `<name>.part` while an MD5 is computed. If Amazon supplied an MD5 and it doesn't match, the part file is deleted and the item is recorded as failed. Otherwise the file is atomically renamed into place.
- The file's modified time is set to the date the photo was taken (`contentProperties.contentDate`), falling back to the upload date.
- **Retries:** connection errors, `429` and `5xx` responses get exponential backoff (honouring `Retry-After`, up to 7 attempts). `401` and `403` stop the run with exit code 2, because the session is no longer valid.

## 4. Local state

`<dest>/.amazon-photos-dl.sqlite` has two tables:

| Table | Contents |
|---|---|
| `done` | `id, path, size, md5, at` for every downloaded node. A node is skipped if it's in this table **and** its file still exists |
| `meta` | `owner` = the Amazon `ownerId` that first used this folder |

On each run the first listed node's `ownerId` is compared with `meta.owner`. A mismatch stops the run (exit code 3), so two people's libraries can't be merged into one folder by accident.

**Filename collisions:** two different items with the same name in the same month folder get the first 8 characters of the node ID appended, for example `IMG_0001_node0001.jpg`.

## Design decisions

| Decision | Reason |
|---|---|
| A real browser for sign-in | It works with every Amazon security feature, and the tool never handles passwords |
| No saved sessions | Each run proves the person running it owns the account |
| A single script file | Easy to read and audit, and nothing to package |
| SQLite rather than JSON for state | Safe under concurrent writes from worker threads, and crash-tolerant |
| Date folders by date taken | Matches how people browse photos, and mirrors what the Amazon Photos web app shows |

## Testing

`tests/test_mock.py` runs a local HTTP server that imitates the Amazon endpoints, including the redirect and pagination, and exercises:

- a full download, then resuming with new items
- splitting large libraries by date range
- checksum failures
- expired sessions
- the folder ownership guard
- a sign-in being required on every run
- the temporary browser profile being deleted

No Amazon account is needed.
