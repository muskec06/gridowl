# Install, run and update gridowl

For who runs the server. Every block named after ```` ```bash ```` is run by
`scripts/guide_check.sh` as it stands here, so the guide cannot drift from the software.

## 1. What is needed

- A Linux server with 2 processors, 4 GB memory and 20 GB disk to start with, git, and Docker
  Engine with the Compose plugin (`docker compose version` answers).
- A name for the server (here `gridowl.example`) that leads to it. HTTPS is not a choice: the
  sign-in works only over it.
- A second place for backups. They are on the same server until you copy them away.
- Later, for real data: the accounts in section 9. gridowl works without them, by workbook.

## 2. Get it and give it its secrets

```bash
git clone https://github.com/muskec06/gridowl.git /opt/gridowl
cd /opt/gridowl/deploy
```

All commands from here on are run in `/opt/gridowl/deploy`.

```bash secrets
cp env.example .env
chmod 600 .env
docker build -t gridowl ..
sed -i "s|^GRIDOWL_DB_PASSWORD=.*|GRIDOWL_DB_PASSWORD=$(openssl rand -hex 24)|" .env
sed -i "s|^GRIDOWL_SECRET_KEY=.*|GRIDOWL_SECRET_KEY=$(docker run --rm gridowl python -m gridowl.core.secrets)|" .env
```

**Keep a copy of `.env` in your password safe, away from the server.** Without
`GRIDOWL_SECRET_KEY` neither the stored passwords nor any backup can be read, by nobody.

Backups go to a folder that you can copy away. It belongs to user 10001, as whom gridowl runs:

```bash backups
sudo install -d -o 10001 -g 10001 -m 700 /srv/gridowl-backups
echo 'GRIDOWL_BACKUP_PLACE=/srv/gridowl-backups' >> .env
```

## 3. Start

```bash start
docker compose up -d --build --wait
curl -s http://127.0.0.1:8000/api/health
```

The answer has `"status":"ok"`. When a setting is missing or unsafe, gridowl does not start and
says which one: `docker compose logs app`.

## 4. HTTPS in front

gridowl listens only on the server itself. A web server in front ends HTTPS and passes everything
on, with the client's address in `X-Forwarded-For`. With Caddy, which also gets the certificate,
this is the whole `/etc/caddy/Caddyfile`:

```caddy
gridowl.example {
    reverse_proxy 127.0.0.1:8000
}
```

Only ports 80 and 443 are open to the outside.

## 5. The first organization

```bash organization
docker compose exec app python -m gridowl.organizations create "My Company" --email me@example.com
```

Open the link it prints, with your server's name in place of `YOUR-ADDRESS`, and choose the
password. **The first organization runs the installation**: only its admins see
*Settings > System* and the backups. So create your own first, also when you will serve others.

`python -m gridowl.organizations list | off ID | on ID` shows them and switches one off: nobody
signs in, no job runs, all data stays.

## 6. From empty to the first offer

The *Today* page lists what is missing, in this order, and each line leads to its page:

1. *Settings > Companies*: the market participant.
2. *Settings > Settlement units*: what is settled together, with its direction.
3. *Settings > Sites*: place with latitude and longitude, for the weather.
4. *Meters*: each with the number the portal uses, its site and its settlement unit.
5. *Meters > Import Excel*: one workbook per meter and month
   ([format](integrations/meter-excel.md)), or a connection (section 9) and the job
   *Fetch meter readings*. A week is the least; with a year gridowl trains a model of its own.
6. *Forecast*: make one now; from then on it is made every morning.
7. *Offers*: take the forecast over, look at it, approve it, save the file for the market's screen.

People are invited in *Settings > Users*: gridowl shows a link that you hand over.

## 7. Backups

Every night at 02:30 gridowl writes one sealed file, and one at the very first start. Kept are the
newest of the last 7 days, 5 weeks and 12 months. *Settings > System* shows the last one; admins
are told when it is late.

```bash backup
docker compose exec app python -m gridowl.backup create
docker compose exec app python -m gridowl.backup list
```

`python -m gridowl.backup check FILE` reads a whole one without changing anything.

Copy `/srv/gridowl-backups` to another place every day; the files are encrypted.

### Put one back

The present database is kept under another name, so nothing is lost by a wrong choice. `FILE` is
a name from the list, where the newest stands first:

```bash restore
docker compose stop app
docker compose exec db psql -U gridowl -d postgres -c 'ALTER DATABASE gridowl RENAME TO gridowl_before'
docker compose exec db createdb -U gridowl gridowl
docker compose run --rm app python -m gridowl.backup restore FILE
docker compose up -d --wait
```

Everybody signs in again. When all is well, remove the kept one:

```bash drop
docker compose exec db dropdb -U gridowl gridowl_before
```

**On a new server** (the old one is gone): sections 2 to 4 with the `.env` from your password safe
in place of a new one and the copied files in `/srv/gridowl-backups`, then the block above.

## 8. Update, and the way back

```bash update
docker compose exec app python -m gridowl.backup create
git -C .. rev-parse HEAD
git -C .. pull --ff-only
docker compose up -d --build --wait
```

Write down the second line: it is the way back. Jobs in progress finish first, so stopping may
take two minutes. The database is brought to the new version at the start.

An older version cannot read a newer database. To go back:
`git -C .. checkout THE-LINE-YOU-WROTE-DOWN`, `docker compose build`, then *Put one back* with the
backup made just before the update.

## 9. Connections to real systems

gridowl calls no outside address that is not named in `.env`. Add one at a time, then
`docker compose up -d`.

| System | In `.env` | In the app | Before it works |
| --- | --- | --- | --- |
| Metering portal | host in `GRIDOWL_CONNECTOR_HOSTS` | Settings > Connections | user and password of the portal |
| EPİAŞ prices | `GRIDOWL_TRANSPARENCY_*`, hosts in the list | nothing | an account of the platform |
| EPİAŞ day-ahead market | `GRIDOWL_CAS_URL`, hosts in the list | connection with participant | test account; the server's address allowed by EPİAŞ |
| TEİAŞ balancing market | host in the list | connection with participant | account; the server's address allowed by TEİAŞ |
| EPİAŞ settlement | `GRIDOWL_CAS_URL`, host in the list | connection with participant | account; its fields are assumed until seen ([note](integrations/epys.md)) |
| Weather | `GRIDOWL_WEATHER_*` | site with place | the free service is for non-commercial use only |
| Mail | `GRIDOWL_SMTP_*` | Settings > Notifications | a mailbox that may send |

**What is sent to a market binds you financially.** A connection starts with *Files only*:
gridowl makes the file, a person uploads it. *With a person's approval* sends each one after a
person has confirmed it. Nothing is ever sent by itself. Begin with the market's test system and
*Files only*, compare for some days, and only then change it.

## 10. When something is wrong

*Settings > System* shows what works; admins are also notified. When the whole server is away
gridowl cannot tell anybody: let a service outside ask `https://gridowl.example/api/health`, which
answers 503 when a part has stopped.

| What you see | What to do |
| --- | --- |
| *Nothing new* at a source | open the log of its job in *Jobs*; is the site itself working? |
| Connection says the sign-in was refused | the password has changed: enter it in the connection, press *Test* |
| Connection says the host is not allowed | its name is missing in `GRIDOWL_CONNECTOR_HOSTS` |
| Readings missing on the day of the offer | import the workbook, or run *Fill late hours*; filled hours are marked and replaced later |
| *Late* or *failed* job | its log says why; *Run now* after the cause is gone |
| Disk nearly full | `docker system df`; `docker image prune` removes old versions of the image |
| gridowl does not start | `docker compose logs --tail 50 app`; the last line names the setting |
| ... and says `Can't locate revision` | the database is newer than the software: *Put one back* (section 7) or update |
| A person forgot the password | an admin makes a new link in *Settings > Users* |
| A person lost the phone with the codes | one of their recovery codes; else an admin switches the second factor off in *Settings > Users* |
| The only admin lost it | `docker compose exec app python -m gridowl.organizations second-factor-off me@example.com` |
| The only admin forgot the password | `docker compose exec app python -m gridowl.organizations link me@example.com` |
