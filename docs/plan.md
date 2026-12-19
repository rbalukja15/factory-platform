# Plan

## Phases

**0. Foundation (now)**
- Login and roles (owner, office, shift leader; later gate operator, driver, worker)
- Employee list, synced with the terminal (`employeeNo` on the terminal = our external id)
- Settings: shift templates, tolerances, pay rules with effective dates
- Audit log of every correction
- Albanian, phone-first UI

**1. Workforce (now)**
1. Terminal sync: HTTPS push (HTTP Listening) as the live feed, plus a nightly ISAPI backfill that fills gaps
2. Shift detection from punches (no roster)
3. Timesheets: worked hours, night hours, overtime, late/early
4. Daily exceptions list for shift leaders (missing punches, odd shifts), fixed in the app with an audit trail
5. Leave and absences
6. Pay calculation (gross to net, premiums, advances), run in parallel with the accountant first
7. Monthly payroll export for the accountant (format deferred)

**2. Scrap intake:** suppliers and price list, weigh tickets (scale or photo), supplier balances and payments, yield per supplier.

**3. Production and stock:** shift production log, material balance (in vs out), finished goods stock with QR labels, cost per crate or metre of pipe.

**4. Orders and delivery:** orders and quotes, delivery board and picking lists, driver app with proof of delivery, customer balances, links to invoices from the fiscal system.

**5. Dashboard and AI:** owner dashboard on phone, machine maintenance, AI (orders from WhatsApp, forecasts).

**Cross-cutting, later:** exports to the accounting software (Alfa or Finance 5) for payroll, purchases, sales records and payments.

## Users

- Father (owner): phone dashboard, approvals
- Office / accountant: corrections, exports
- Shift leaders: daily exceptions
- Later: gate operator, drivers, workers (own hours, leave requests)

## Factory answers (2026-12-19)

- Shifts: M 06-14, A 14-22, N 22-06. No D shift for now.
- Breaks are not counted for now: a shift pays its full length.
- Lateness/earliness tolerance: 10-15 minutes at most; the settings use 15.
- Shifts under 2 h or over 17 h do not count; adaptable later. Double shifts are allowed.
- Overtime starts after 8 hours in a day.
- Shift leader responsibilities: to be worked out later.
- The 7 enrolled people who never punch: probably the owner and a couple of others. Rule to introduce: the owner punches too.
- Public holidays: Bank of Albania calendar (2027 loaded). Holidays are currently counted as days by the owner, and people work on them too.
- Premium percentages and contribution/tax rates: not set; decide after looking at the policies, and list all salaries (not known yet).

## Open questions

- Pay rules from the accountant: base pay, premiums (and whether they add up), advances, contributions and tax
- Which shift leader is responsible for which people
- Is a holiday paid when nobody works?
- Which accounting system exactly, and can the fiscal system export issued invoices?

## Risks

- Shift leaders not using the exceptions list
- Messy data while workers get used to the terminal
- Wrong pay damages trust: the accountant must sign off before go-live
- Support load on Mario
