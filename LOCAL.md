# Deploy QuickStay locally with Docker on WSL or Linux

Use this guide to run a private preview on your computer. All commands run in
**Ubuntu Bash**, from the repository root. Run one block at a time and check
the result before continuing. No Supabase account, cloud database, host Python,
SMTP account or active pipeline is required.

| Service | What it runs | Where to access it |
| --- | --- | --- |
| web | Flask on Python 3.11, with automatic migrations and reload | [QuickStay](http://localhost:5000) |
| db | PostgreSQL 15 with a persistent data volume | Inside Compose at `db:5432` |
| mail | Mailpit captures outgoing messages, including verification codes | [Local inbox](http://localhost:8025) |

The two browser ports bind to loopback. Keep this setup private. Anyone with
access to the inbox can see verification codes. Use fictional guest data.
The Flask development server and captured email are for local testing only.

## 1. Check Docker and open the project

On Windows, start Docker Desktop with its WSL 2 engine and enable integration
for Ubuntu if you use Desktop. If Docker Engine already runs inside Ubuntu,
keep using that engine. Switching engines can make existing volumes appear missing.
On Linux, start your Docker service. Install [Docker with Compose](https://docs.docker.com/get-docker/)
if needed. Use a recent Compose plugin that supports inline Dockerfiles and `--wait`.

```bash
cd ~/finalizing_projects/quickstay
pwd
git status -sb
docker version
docker compose version
docker info >/dev/null && echo "Docker is reachable"
openssl version
ls compose.local.yaml local_server.py requirements.txt
```

For a new machine, clone the repository first and adjust the path above.
The first build needs internet access for images and Python dependencies.
Use `compose.local.yaml` explicitly throughout. Bare `docker compose up`
selects a different configuration.

## 2. Choose your path before creating secrets

```bash
ls -la .env.local
docker volume ls --filter label=com.docker.compose.project=quickstay-local
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

- **Existing checkout** with `.env.local` and volumes: keep the file and volumes.
  Skip secret generation. If already running, go to step 3 and then step 5.
  Before upgrading existing data, take the backup in step 9.
- **Existing volumes but missing file**: stop here and recover the original
  `.env.local` from your private backup. Changing the environment variable
  does not change a password in an initialized PostgreSQL volume.
- **Fresh install**: a missing file and no matching volumes are expected.
  Run the following block once if the file is absent. If you brought your
  own valid file, use it as is.

```bash
(
  set -eC
  umask 077
  db_password=$(openssl rand -hex 24)
  secret_key=$(openssl rand -hex 32)
  printf 'DB_PASSWORD=%s\nSECRET_KEY=%s\n' "$db_password" "$secret_key" > .env.local
)
```

The first value goes into a database URL. Hex avoids URL delimiter issues.
The second signs browser sessions. Keep both private and stable.

## 3. Prepare the checkout and validate the configuration

```bash
chmod 600 .env.local
git check-ignore -v .env.local
mkdir -p app/static/images/rooms/uploads
qs() { docker compose --env-file .env.local -f compose.local.yaml "$@"; }
qs config -q && echo "Compose configuration OK"
```

Define `qs` again whenever you open a new Bash terminal. It passes the same
two file options every time. Check that Git reports an ignore rule. Avoid
printing the full Compose configuration because it can contain secrets.
If you exported `DB_PASSWORD` or `SECRET_KEY` in this shell for another
project, unset them first so the local file supplies the values.

## 4. Build and start

```bash
time qs up -d --build --wait
qs ps
```

Compose builds the web image, starts PostgreSQL and Mailpit, waits for the
database, then runs `flask db upgrade` before serving requests. The first
build may take several minutes. Expect healthy web and db containers and a
running mail container. Record the real elapsed time for comparison later.

On a fresh volume, grant the application user ownership of the upload directory.

```bash
qs exec -u root web chown quickstay:quickstay /srv/app/static/images/rooms/uploads
qs exec web test -w /srv/app/static/images/rooms/uploads && echo "Uploads writable"
```

## 5. Verify the services and inventory

```bash
qs ps
qs exec web flask db current
qs exec db psql -U quickstay -d quickstay -c 'SELECT count(*) AS rooms FROM rooms;'
curl -fsS -o /dev/null -w 'Rooms HTTP %{http_code}\n' http://localhost:5000/rooms
curl -fsS -o /dev/null -w 'Inbox HTTP %{http_code}\n' http://localhost:8025/
```

Look for `(head)` and two HTTP 200 responses. If the count is zero and you
want the sample inventory, run the next command once. Skip it for existing rooms.

```bash
qs exec web flask seed-rooms
```

Open [Rooms](http://localhost:5000/rooms). The three samples are Courtyard
Queen, Garden Terrace and Family Loft. The seed command refuses to overwrite
existing inventory. It creates no users or reservations.

## 6. Create the first administrator

1. Open [registration](http://localhost:5000/auth/register) in a normal window.
   Use a unique test account such as `admin@example.test`.
2. Keep that tab open. Read the verification code in [Mailpit](http://localhost:8025)
   in a second tab. Enter it in the original tab to finish registration.
3. Substitute your verified address below. Confirm only the intended account.

```bash
qs exec web flask admin promote admin@example.test
```

4. Sign in again after promotion and open the [dashboard](http://localhost:5000/admin/dashboard).
5. In a private window, register and verify a second account for guest testing.
   Leave that account as a guest.

Existing administrators can sign in directly. On the original WSL preview,
`.local-logins` may contain initial demo credentials. Keep that file private.
Use password recovery through Mailpit if a password has changed.

## 7. Perform a manual acceptance test

| Check | Expected result |
| --- | --- |
| Search as the guest for two available future nights at Courtyard Queen | At the original PKR 8,500 nightly rate the total is PKR 17,000 |
| Reserve the room and open My bookings | Confirmed stay and downloadable PDF with matching dates and amount |
| Search again for the same room and dates | Overlapping nights are unavailable |
| Open the admin calendar | Both booked nights are highlighted. Checkout day is free unless another stay starts then |
| Check admin bookings and export CSV | The reservation and amount match the guest view |
| Open the dashboard from the guest window | Guest access is denied or redirected |
| Add an extra photo to a sample room in Admin > Rooms | The guest can see it after a refresh |
| Send a test contact inquiry and reply from Admin > Inbox | The reply arrives in Mailpit |
| Check Admin > Audit | Administrative changes appear in the history |

Keep the test reservation and photo until step 8. The [README screenshots](README.md#-screenshots)
show illustrative data. Your totals, dates and occupancy depend on your own bookings.

## 8. Measure and verify persistence

```bash
docker stats --no-stream $(qs ps -q)
for run in 1 2 3 4 5; do
  curl -fsS -o /dev/null -w 'HTTP %{http_code} in %{time_total}s\n' http://localhost:5000/rooms
done
qs stop
time qs up -d --wait
qs ps
```

Compare warm startup time with step 4. Record the five response times, memory
and CPU on the same machine. These are local observations, not a load test.
Reopen the booking and uploaded photo. Both should remain. Cancel the future
test stay as the guest and check the calendar again. Mailpit messages are temporary.

## 9. Back up before upgrades

Pause edits and bookings while taking both backups. Run with the stack up.
Keep these files outside Git and protect them like the database.

```bash
(
  set -e
  umask 077
  dest="$HOME/quickstay-backups/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$dest"
  qs exec -T db pg_dump -U quickstay -Fc quickstay > "$dest/quickstay.dump"
  qs exec -T web tar -czf - -C /srv/app/static/images/rooms/uploads . > "$dest/uploads.tar.gz"
  qs exec -T db pg_restore -l < "$dest/quickstay.dump" >/dev/null
  tar -tzf "$dest/uploads.tar.gz" >/dev/null
  echo "Archive listings verified in $dest"
)
```

Store the matching secrets separately in a password manager. Listing archives
checks readability. Test a full restore in a separate database and uploads
volume before relying on a backup for recovery.

## 10. Daily operations and troubleshooting

```bash
qs logs --tail=60 web db mail
qs stop
qs up -d --wait
```

Use `qs restart web` after adding migrations. For dependency or environment
changes run `qs up -d --build --wait`. Source files mount from your checkout.
Optional `HOTEL_ADDRESS`, `HOTEL_PHONE` and `HOTEL_EMAIL` in `.env.local`
appear publicly on the contact page. The timezone is Asia/Karachi.

`qs down` removes containers and the network while preserving named volumes.
**Avoid `down -v` and volume pruning**. The `quickstay-local_postgres` and
`quickstay-local_uploads` volumes hold the database and uploaded photos.

| Symptom | Action |
| --- | --- |
| Docker cannot connect | Start the selected engine and confirm `docker info` works inside Ubuntu |
| Unknown `dockerfile_inline` or `--wait` | Update the Compose plugin and run `qs config -q` again |
| Port already allocated | Inspect `docker ps`. Reuse the running preview or change only the host port in the matching loopback mapping and browser URL |
| Web keeps restarting | Read `qs logs --tail=100 web db`. Check the original password and migration errors before retrying |
| Upload permission denied | Repeat the ownership and write checks in step 4 |
| Verification email missing | Check `qs ps`, the recipient in Mailpit and the web logs. Request a fresh code after the cooldown |
| Windows browser cannot connect | Test with curl in WSL, try 127.0.0.1 in the browser and check WSL localhost forwarding |

## Before enabling automation

Confirm the tests above pass, backups are readable and secrets are ignored.
Review the pipeline targets and credentials separately. Jenkins has a pause
guard and the existing deployment configuration targets other infrastructure.
A local Docker success does not verify remote deployment. No pipeline changes
are needed to run this guide.

## Additional checks for the existing preview

- On the original preview database, try reviewing completed sample stay #4 if it is still present. Hiding a review in Admin > Reviews removes it from the rating average.
- Blocking a test customer in Admin > Customers ends their session and preserves their reservations. Unblock them after testing.
- Each room supports a cover and up to five additional images. See [demo image credits](app/static/images/rooms/demo/sources.txt). PDF receipts document agreed amounts. The app does not collect payments.
- Compare the overview chart with its CSV for a day, seven days or a calendar month. Confirmed PKR amounts are allocated by night. The overall current and future confirmed total stays independent of chart filters.
- Occupancy uses the current room count, including offline rooms, even for historical dates. Booking CSV exports follow active filters and omit guest contact details.
