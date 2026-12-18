# QuickStay on WSL

Open http://localhost:5000 and http://localhost:8025 for the captured test inbox.
Only the web app and inbox publish ports, both on loopback. Use test data only.
On the original WSL checkout only, display the local demo logins with `cat .local-logins`.
These passwords are the initial values and will change if you use password recovery.

## First run on a fresh WSL checkout

Skip this section for an existing installation. From the project root, with Docker
Compose running, generate local secrets once and start the services.

```bash
(umask 077; set -C; printf 'DB_PASSWORD=%s\nSECRET_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" > .env.local)
mkdir -p app/static/images/rooms/uploads
docker compose --env-file .env.local -f compose.local.yaml up -d --build --wait
docker compose --env-file .env.local -f compose.local.yaml exec -u root web chown quickstay:quickstay /srv/app/static/images/rooms/uploads
docker compose --env-file .env.local -f compose.local.yaml exec web flask seed-rooms
```

Register your own account at http://localhost:5000/auth/register. Replace the example
email below with that account to promote it. Demo credentials and data stay local.

```bash
docker compose --env-file .env.local -f compose.local.yaml exec web flask admin promote admin@example.test
```

## Stop and start

```bash
docker compose --env-file .env.local -f compose.local.yaml stop
docker compose --env-file .env.local -f compose.local.yaml up -d --wait
```

Keep Docker running. The database and uploads live in named Docker volumes.
Keep .env.local private and keep the original database password. Do not use
`down -v` unless you intend to delete the local data. Mailpit is temporary.
The app mounts the current checkout and reloads Python changes. Restart the web
service after adding migrations. Use `up -d --build --wait` for dependency changes.

## Inspect

```bash
docker compose --env-file .env.local -f compose.local.yaml ps
docker compose --env-file .env.local -f compose.local.yaml logs --tail=60 web
docker compose --env-file .env.local -f compose.local.yaml exec db psql -U quickstay -d quickstay
```

## Trying guest services

- Sign in as the guest and open My bookings. On the original preview database, booking #4 is a completed sample stay you can review.
- Open a room in Admin > Rooms to upload or remove its cover photo. Uploaded images live in the Docker uploads volume.
- In Admin > Customers, block or unblock a demo customer. Blocking signs them out and preserves reservations.
- Submit a message at /contact and reply from Admin > Inbox. Inspect the email at http://localhost:8025. All preview mail stays in Mailpit.
- Admin > Reviews controls visibility. Hiding a review also removes its rating from the average.

## Phase 4 preview

Run the build again after checking out this version. The new image includes ReportLab, Pillow and phone number validation. The web service applies the gallery migration at startup.

```bash
docker compose --env-file .env.local -f compose.local.yaml up -d --build --wait
```

Optional public hotel details are read from `HOTEL_ADDRESS`, `HOTEL_PHONE` and `HOTEL_EMAIL` in .env.local. Set these to details guests may see. Run the command above again after editing them. Leave the fields empty to display the contact form alone.

- Guests can browse dates, enlarge photos, see the total and download their own PDF from **My bookings**. Receipts record the agreed booking amount. No payments are collected.
- Use **Admin > Rooms** to upload a cover and up to five additional photos. The seed rooms use illustrative photos. Replace them with property photos for real use.
- **Admin > Calendar** links each date to pending and confirmed reservations occupying that night. A check-out date is excluded.
- **Overview** shows a day, seven days starting at the selected date, or the containing calendar month. The chart and report CSV allocate confirmed PKR bookings by night. The full confirmed booking total at the top of the dashboard covers current and future stays and does not change with the chart filters.
- Occupancy uses the current room count for all dates, including offline rooms. Historical inventory changes are not tracked. **Bookings > Export CSV** respects the selected filters and excludes customer contact details.
- Local image credits are listed in app/static/images/rooms/demo/sources.txt. The original demo room names and IDs remain in PostgreSQL.

## Account verification and audit history

Rebuild after Phase 5A using the command above. Register at http://localhost:5000/auth/register and read the code at http://localhost:8025. Enter it in the original browser tab. Existing accounts do not need to register again.

Visit http://localhost:5000/admin/audit as an admin to review changes. Finish verification before promoting a new account. Promotion ends the previous login session. The preview uses HTTP and private Mailpit SMTP without production credentials.
