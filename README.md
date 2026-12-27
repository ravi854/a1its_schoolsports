# A1ITS SchoolSports (`a1its_schoolsports`)

**School Sports, Athletics Days, Parent Consent & Travel Slips, Gear Handover E-Sign, Certificates & Tuckshop POS for Frappe / ERPNext v16 + Education.**

Built by [A1ITS](https://a1its.net), `a1its_schoolsports` extends ERPNext v16 and Frappe Education into a complete school sports and athletics day management platform.

## Key Features
- **Student Rosters, Houses & Squad Registration:** Map athletes to Sports Houses (`Student Batch Name`, e.g., Red House, Blue House) and Age Brackets (`Student Group`, e.g., Under-15, Under-17) and sync squads directly into `Event` & `Event Participants` in one click.
- **Unified Mobile Portal (`/schoolsport-mobile`) & Parent Consent (`/parent-consent`):** Mobile-first web experience for Parents, Students, Coaches, and Teachers — featuring HMAC-secured consent & travel arrangement slips (`School Bus`, `Parent Drop-Off`, `Lift Club`, `Own Transport`), Coach Security PIN scoreboard protection, bus roll-call manifests, and downloadable PDF certificates.
- **Coach & Sports Admin Hub (`/desk/coach-hub`):** Record live match and track scores (`Sports Match Result`), auto-calculate house & team league standings (`P / W / D / L / GF / GA / GD / PTS`), and bulk-generate printable **Sports Certificates** (`SchoolSport Achievement Certificate`).
- **1-Click Weather Delay & Schedule Shift Broadcast:** Alert all registered guardians via Email, SMS, and 1-tap WhatsApp links directly from `Event` whenever heat times or venues shift.
- **Sports Gear Check-Out, Inspection & Dual E-Sign (`/gear-sign`):** Track shared sports gear issued to coaches via `Stock Entry` (`Material Issue` / 1-click `Material Receipt` return) with condition grading, printable custody sheets, touch-screen digital signatures, strict post-submit status locking, and the color-coded **Sports Day Equipment Check-Out and Return** audit report.
- **Event Budgeting & Tuckshop / Ticket POS:** Link events to dedicated `Cost Center` budgets (medals, refreshments, tents, decorations) and run real-time cash/card stall sales using ERPNext Point of Sale.

## Installation (Frappe / ERPNext v16)
```bash
bench get-app https://github.com --branch version-16
bench --site your-site.local install-app a1its_schoolsports
bench --site your-site.local migrate

License

MIT License — Copyright (c) 2026 A1ITS (Pty) Ltd
