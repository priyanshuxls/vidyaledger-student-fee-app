<p align="center"><img src="docs/edupal-logo.jpg" width="96" alt="EduPal Logo"/></p>

# EduPal — Student Management & Fee Reporting Platform

A production-oriented full-stack web application and relational database showcase for managing **students, departments, academic terms, courses, enrollments, INR tuition invoices, UPI/NEFT/Card receipts, overdue aging reports, and role-based access control**.

**Live Demo:** https://vidyaledger-664229179067.asia-south1.run.app

---

## Highlights

- **Multi-School Platform & Unique School IDs:** Create real schools (`CBSE`, `ICSE`, `State Board`, `IB`, `University`) with unique School IDs (`SCH-DPS-001`, etc.), board affiliation, address, and principal details printed automatically on official fee receipts. Students, classes, enrollments, invoices, payments, reports, and audit logs are strictly isolated per School ID.
- **Full-Stack Web App (Python FastAPI + React + TypeScript):** Deployed on Google Cloud Run with Firebase Authentication (Google Sign-In) and Firestore Enterprise.
- **Role-Based Access Control (RBAC):** Server-enforced permissions for `admin`, `accountant`, and `viewer` roles using verified Firebase ID tokens, with per-School-ID staff assignment.
- **Flat, Icon-Driven UI:** Single-layer hairline panels, flat KPI/summary strips (no nested card-in-card layouts), `lucide-react` icon system, and printable school-branded receipts.
- **Indian Institutional Context (`₹` INR):** Realistic Indian school dataset (wings, classes, students, term fees, `UPI` / `NEFT` / `Card` / `Cash` / `Cheque`, Indian numbering format, partial installments, overdue & refunded edge cases).
- **Companion MySQL 8+ Showcase:** Normalized 3NF DDL schema, `ON DELETE RESTRICT` rules, `CHECK` constraints, generated columns, stored procedures, triggers, reporting views, analytical queries (`WITH ROLLUP`, window functions), and Mermaid Crow's Foot ER diagram.

---

## Role-Based Access Matrix

| Capability | `admin` | `accountant` | `viewer` |
|---|:---:|:---:|:---:|
| View dashboard, students, courses, fees & reports | Yes | Yes | Yes |
| Export CSV reports | Yes | Yes | Yes |
| Register / update students & enroll in courses | Yes | Yes | — |
| Apply invoice discounts & record / refund payments | Yes | Yes | — |
| View operational audit log | Yes | Yes | — |
| Create/delete courses, delete unbilled students, trigger seed | Yes | — | — |
| Manage team roles | Yes | — | — |

---

## Core Modules

1. **Overview Dashboard:** INR KPIs, Department Revenue (Collected vs. Outstanding), Overdue Aging buckets (`Current`, `1–30`, `31–60`, `60+ days`), Payment Mode breakdown, Course Seat Utilization, and Recent Receipts.
2. **Students:** Search/filter directory, CRUD operations (hard-delete blocked when invoice history exists), and slide-over **Student Fee Statement** ledger.
3. **Courses & Enrollments:** Manage departments, academic terms, courses, seat capacities, and transactional **Enroll & Auto-Bill** workflow.
4. **Fee Invoices & Receipts:** Discount adjustments, installment payments with overpayment guards, refunds (never hard-deleting settled payments), and **printable fee receipts**.
5. **Reports & Exports:** Outstanding Fees, Course Enrollment, Payment History, and Defaulters Summary with one-click **CSV export**.
6. **Audit Log & Team Roles:** Append-only operational history and admin role assignment UI.

---

## Companion MySQL 8+ Database Showcase

Run the relational scripts in order against a MySQL 8+ instance:

1. [`database/mysql/01_schema.sql`](database/mysql/01_schema.sql) — 3NF schema (`departments`, `academic_terms`, `courses`, `students`, `enrollments`, `fee_invoices`, `payments`, `audit_logs`) with PK/FK, `ON DELETE RESTRICT`, `CHECK` constraints, generated `total_amount`, and composite indexes.
2. [`database/mysql/02_triggers_and_procedures.sql`](database/mysql/02_triggers_and_procedures.sql) — `sp_enroll_student`, `sp_record_payment`, payment immutability trigger, and invoice audit trigger.
3. [`database/mysql/03_views.sql`](database/mysql/03_views.sql) — `vw_student_directory`, `vw_outstanding_fees`, `vw_course_enrollment_summary`, and `vw_payment_history`.
4. [`database/mysql/04_seed_and_reports.sql`](database/mysql/04_seed_and_reports.sql) — Sample Indian dataset, `GROUP BY ... WITH ROLLUP`, window-function rankings, and reconciliation query.
5. [`docs/er_diagram.md`](docs/er_diagram.md) — Crow's Foot ER diagram (renders natively on GitHub) plus steps to reverse-engineer into a `.mwb` file in **MySQL Workbench**.

---

## Local Setup (Web App)

### 1. Configure Firebase
Copy the example config files and fill in your Firebase project values:
```bash
cp firebase-applet-config.example.json firebase-applet-config.json
cp .firebaserc.example .firebaserc
```
Also update the verified bootstrap admin email in `firestore.rules` before releasing rules to your Firestore database.

### 2. Install & Build Frontend
```bash
cd frontend
npm install   # or: bun install
npm run build
cd ..
```

### 3. Run FastAPI Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export GOOGLE_CLOUD_PROJECT=your-project-id
export FIRESTORE_DATABASE_ID=vidyaledger-db
python3 server.py
```
Open `http://localhost:8080`.

---

## Repository Structure

```text
├── backend/                     # Python FastAPI API (Firebase Admin ID token verification, RBAC, transactions)
│   ├── main.py                  # REST endpoints + built SPA serving
│   ├── auth.py                  # Token verification & atomic first-admin bootstrap
│   ├── firebase_client.py       # Named Firestore Enterprise client
│   ├── models.py                # Pydantic v2 validation schemas
│   └── seed.py                  # Realistic Indian university dataset (INR / UPI)
├── frontend/                    # React + TypeScript + Vite web application
│   └── src/
│       ├── pages/               # Dashboard, Students, Courses, Fees, Reports, Audit Logs, Roles
│       └── components/          # Modal, Printable Receipt, Fee Statement Drawer, Status Badges
├── database/mysql/              # Companion MySQL 8+ DDL, Triggers, Procedures, Views & Reports
├── docs/er_diagram.md           # Mermaid Crow's Foot ER Diagram + MySQL Workbench guide
├── firebase-blueprint.json      # Data model blueprint
├── firestore.rules              # Least-privilege Firestore security rules
├── server.py                    # Shell-free ASGI entrypoint honoring $PORT
├── Procfile                     # Cloud Run process declaration
└── requirements.txt             # Python dependencies
```

## License

[MIT](LICENSE)
