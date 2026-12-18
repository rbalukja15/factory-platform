#!/usr/bin/env python3
"""
On-site check for a Hikvision access control / attendance terminal.

Usage (on a PC connected to the factory network):
    python check_hikvision.py <terminal-ip> [username] [days]

Example:
    python check_hikvision.py 192.168.1.64 admin 7

It asks for the password (nothing is shown or saved), then:
  1. Reads device info (model, firmware, serial)
  2. Reads the device clock, to check that the time is correct
  3. Checks whether HTTP Listening (push) is supported, and over which protocols
  4. Pulls the last N days of access events (punches)
  5. Writes punches.csv (raw punches) and daily.csv (first/last punch per person per day)

Only reads from the terminal. It changes nothing.
Needs Python 3.8+ and no extra packages.
"""

import csv
import getpass
import json
import sys
import urllib.error
import urllib.request
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import xml.etree.ElementTree as ET

PAGE_SIZE = 30  # many terminals refuse more than 30 per page


def build_opener(base_url, user, password):
    mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
    mgr.add_password(None, base_url, user, password)
    return urllib.request.build_opener(
        urllib.request.HTTPDigestAuthHandler(mgr),
        urllib.request.HTTPBasicAuthHandler(mgr),
    )


def request(opener, url, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with opener.open(req, timeout=15) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")


def strip_ns(xml_text):
    """Parse ISAPI XML and drop namespaces so tags are easy to read."""
    root = ET.fromstring(xml_text)
    for el in root.iter():
        if "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def section(title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def check_device_info(opener, base):
    section("1. Device info")
    status, text = request(opener, f"{base}/ISAPI/System/deviceInfo")
    if status == 401:
        print("Wrong username or password (401).")
        sys.exit(1)
    if status != 200:
        print(f"Failed: HTTP {status}\n{text[:500]}")
        sys.exit(1)
    root = strip_ns(text)
    for tag in ("deviceName", "model", "serialNumber", "firmwareVersion",
                "firmwareReleasedDate", "deviceType", "macAddress"):
        el = root.find(tag)
        if el is not None:
            print(f"{tag:22} {el.text}")


def check_time(opener, base):
    section("2. Device clock")
    status, text = request(opener, f"{base}/ISAPI/System/time")
    if status != 200:
        print(f"Could not read time: HTTP {status}")
        return
    root = strip_ns(text)
    local = root.findtext("localTime")
    mode = root.findtext("timeMode")
    tz = root.findtext("timeZone")
    print(f"Device time:   {local}")
    print(f"This PC time:  {datetime.now().astimezone().isoformat(timespec='seconds')}")
    print(f"Time mode:     {mode}   (NTP is best)")
    print(f"Time zone:     {tz}")


def check_http_listening(opener, base):
    section("3. HTTP Listening (push) support")
    status, text = request(opener, f"{base}/ISAPI/Event/notification/httpHosts/capabilities")
    if status != 200:
        print(f"Capabilities not available: HTTP {status}")
    else:
        root = strip_ns(text)
        protos = root.find(".//protocolType")
        if protos is not None:
            print(f"Supported protocols: {protos.get('opt') or protos.text}")
        else:
            print("Capabilities returned, raw (first 800 chars):")
            print(text[:800])

    status, text = request(opener, f"{base}/ISAPI/Event/notification/httpHosts")
    if status == 200:
        root = strip_ns(text)
        hosts = root.findall(".//HttpHostNotification")
        print(f"Configured push targets: {len(hosts)}")
        for h in hosts:
            print("  -", h.findtext("protocolType"), h.findtext("ipAddress") or h.findtext("hostName"),
                  h.findtext("portNo"), h.findtext("url"))


def fetch_events(opener, base, days):
    section(f"4. Access events, last {days} days")
    now = datetime.now().astimezone()
    start = (now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
    search_id = str(uuid.uuid4())
    position = 0
    events = []
    while True:
        body = {
            "AcsEventCond": {
                "searchID": search_id,
                "searchResultPosition": position,
                "maxResults": PAGE_SIZE,
                "major": 5,   # access control events
                "minor": 0,   # all sub-types
                "startTime": start.isoformat(timespec="seconds"),
                "endTime": now.isoformat(timespec="seconds"),
            }
        }
        status, text = request(opener, f"{base}/ISAPI/AccessControl/AcsEvent?format=json", "POST", body)
        if status != 200:
            print(f"Event search failed: HTTP {status}\n{text[:800]}")
            break
        data = json.loads(text).get("AcsEvent", {})
        batch = data.get("InfoList", []) or []
        events.extend(batch)
        total = data.get("totalMatches")
        print(f"  fetched {len(events)} / {total}", end="\r")
        if data.get("responseStatusStrg") != "MORE" or not batch:
            break
        position += len(batch)
    print()
    return events


def write_outputs(events):
    section("5. Results")
    # Keep only events tied to a person (punches)
    punches = [e for e in events if e.get("employeeNoString") or e.get("employeeNo")]
    print(f"Total events: {len(events)}   Person punches: {len(punches)}")

    if events:
        minors = defaultdict(int)
        for e in events:
            minors[e.get("minor")] += 1
        print("Event sub-types (minor code: count):",
              ", ".join(f"{k}: {v}" for k, v in sorted(minors.items(), key=lambda x: -x[1])))

    fields = ["time", "employeeNoString", "name", "minor", "attendanceStatus",
              "currentVerifyMode", "cardNo", "serialNo"]
    with open("punches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for e in punches:
            if "employeeNoString" not in e and "employeeNo" in e:
                e["employeeNoString"] = str(e["employeeNo"])
            w.writerow(e)

    daily = defaultdict(list)
    names = {}
    for e in punches:
        emp = e["employeeNoString"]
        names[emp] = e.get("name", "")
        t = datetime.fromisoformat(e["time"])
        daily[(emp, t.date())].append(t)

    with open("daily.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["employeeNo", "name", "date", "punches", "first", "last", "span_hours"])
        for (emp, day), times in sorted(daily.items()):
            times.sort()
            span = (times[-1] - times[0]).total_seconds() / 3600
            w.writerow([emp, names[emp], day, len(times),
                        times[0].strftime("%H:%M"), times[-1].strftime("%H:%M"), f"{span:.1f}"])

    print(f"People seen: {len(names)}")
    print("Wrote punches.csv and daily.csv in this folder.")
    if any(e.get("attendanceStatus") for e in punches):
        print("Terminal records attendance status (checkIn/checkOut/break) on punches.")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    ip = sys.argv[1]
    user = sys.argv[2] if len(sys.argv) > 2 else "admin"
    days = int(sys.argv[3]) if len(sys.argv) > 3 else 7
    base = ip if ip.startswith("http") else f"http://{ip}"
    password = getpass.getpass(f"Password for {user}@{ip}: ")
    opener = build_opener(base, user, password)

    check_device_info(opener, base)
    check_time(opener, base)
    check_http_listening(opener, base)
    events = fetch_events(opener, base, days)
    write_outputs(events)


if __name__ == "__main__":
    main()
