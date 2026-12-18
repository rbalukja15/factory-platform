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

## Open questions for the factory

- Official shift start/end times; are breaks paid?
- Lateness tolerance; when overtime starts
- Pay rules from the accountant: base pay, overtime/night/Sunday/holiday premiums, advances, contributions and tax
- 53 people enrolled on the terminal vs 46 punching: who are the other 7?
- Which accounting system exactly, and can the fiscal system export issued invoices?

## Risks

- Shift leaders not using the exceptions list
- Messy data while workers get used to the terminal
- Wrong pay damages trust: the accountant must sign off before go-live
- Support load on Mario
