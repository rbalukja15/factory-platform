# Attendance terminal

## Device

- Hikvision DS-K1T671M face recognition terminal, firmware V3.7.0 build 231019, web V5.1.15
- One door ("Door1"); wired network; ISUP not registered
- LAN address 192.168.168.27 (HTTP 80, Hikvision SDK port 8000). Reachable from the office Wi-Fi network (10.10.10.x, gateway 10.10.10.1)
- Auth: HTTP Digest, ISAPI over HTTP
- Clock: correct, time zone `CST-1:00:00` (Hikvision notation for UTC+1). Time mode manual; iVMS-4200 syncs it from the office PC ("Remote Manual Time Sync")
- The iVMS-4200 PC seems to be switched on in the morning (login ~08:26), not 24/7
- 53 persons enrolled (face + card number); card numbers are placeholders, everyone uses face
- Event capacity per model is limited; backfill must run regularly

## Settings changed on 2026-12-18

- Configuration > T&A Status: **Attendance Status Required switched OFF** (mode left at "Manual and Auto", schedule empty).
  Before this, workers had to choose check-in/check-out on screen; recognised faces with no choice produced minor 104 events and no punch.
  After the change, a test scan produced a minor 75 event with no 104s.

## ISAPI endpoints used

- `GET /ISAPI/System/deviceInfo`
- `GET /ISAPI/System/time`
- `POST /ISAPI/AccessControl/AcsEvent?format=json` with
  `{"AcsEventCond": {searchID, searchResultPosition, maxResults: 30, major: 5, minor: 0, startTime, endTime}}`;
  page while `responseStatusStrg == "MORE"`
- `GET /ISAPI/Event/notification/httpHosts/capabilities`: supports HTTP, HTTPS, EHome
- `GET /ISAPI/Event/notification/httpHosts`: 2 slots, both unused (0.0.0.0)

`tools/check_hikvision.py` is a read-only, stdlib-only script that runs all of the above and writes `punches.csv` and `daily.csv` (do not commit those).

## Event codes seen (major 5)

- 75: face authentication passed (the punch)
- 76: face authentication failed
- 104: face recognised but not recorded (seen in bursts every ~4s while no attendance status was chosen); treat as presence evidence only
- 21 / 22: door unlocked / locked (ignore)

## Integration plan

- Live: configure one HTTP Listening slot to push events over HTTPS to the cloud app endpoint
- The ingest URL (`/api/ingest/hikvision/<token>/`) is a secret: whoever has it can forge punches. The admin shows it once when a device is made or rotated. Caddy masks the token in its access log and gunicorn's access log is off, so keep it out of any other log, chat or ticket. Rotate it in the admin if it leaks. Django's request log is filtered the same way.
- Raw events are stored whole (up to `INGEST_MAX_BODY_BYTES`) and never purged. Before the terminal goes live, check whether pushed bodies carry face images; if they do, decide in M2-3b whether to drop the image parts (retention rule to be written here).
- Gap filling: nightly AcsEvent backfill over a VPN (WireGuard on the router or a small on-site box), deduplicated
- Never expose the terminal's web port to the internet
