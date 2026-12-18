# Findings from one week of punches (2026-12-11 to 2026-12-18)

Before the terminal setting change, so noisier than future data. Employees are identified by terminal employee number only.

## How the factory runs

- Three 8-hour shifts, 7 days a week: morning 06-14, afternoon 14-22, night 22-06
- A day group of about 16 people, roughly 07:10-15:35, Monday to Saturday
- People rotate shifts; this week many changed on Monday (e.g. night to afternoon, afternoon to morning, morning to night), but the factory says there is no fixed rota: people rotate based on needs, so shifts must be detected from punches
- Doubles and long shifts happen (e.g. 05:59-21:53), and some people worked 7 days straight

## Numbers

- 1,807 events: 546 successful face scans (75), 334 code 104, 1 failed scan, the rest door open/close
- 46 people punched; 53 enrolled
- 60 of the 546 successful scans are repeats within 2 minutes; about 486 real punches after deduplication
- 140 of the 334 code-104 events were followed by a successful scan within a minute; some bursts never were (e.g. ~100 events over 13 minutes with no recorded check-out)
- Day group chose the right check-in/check-out status 166 of 172 times; shift workers were often wrong, so the terminal status is a hint at most

## What shift detection must handle

1. Night shifts cross midnight: never group by calendar day. A 06:00 punch and a 21:50 punch on the same date are usually the end of one night shift and the start of the next
2. Boundary ambiguity: a punch near 06:00, 14:00 or 22:00 can end one shift or start another
3. Duplicates within a couple of minutes
4. Missing punches: single punches per day are common; some people never punched out all week
5. Doubles and overtime
6. Code 104 as fallback evidence of presence when a punch is missing (should disappear after the setting change)

## Suggested algorithm (to validate)

- Deduplicate successful scans per employee within ~3 minutes
- Snap each punch to nearby shift boundaries (templates: M 06-14, A 14-22, N 22-06, D ~07:00-15:30; doubles M+A, A+N, N+M) within tolerances from settings
- Pair consecutive punches with dynamic programming: maximise a score where a pair matching a single template scores highest, a double scores lower, an irregular 2-17h pair scores lowest, and an unpaired punch scores zero. This resolves midnight crossings and boundary ambiguity better than greedy pairing
- Unpaired punches become exceptions, labelled with the most likely missing side using the person's neighbouring shifts
- Output per shift: employee, shift type, start date, in, out, worked hours, night hours, late/early minutes, overtime, flags
