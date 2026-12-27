# Entity-Relationship Diagram

This Crow's Foot ER diagram models the normalized (3NF) relational schema for **VidyaLedger — Student Management & Fee Reporting Database**.

```mermaid
erDiagram
    DEPARTMENTS ||--o{ COURSES : "offers"
    DEPARTMENTS ||--o{ STUDENTS : "enrolls"
    STUDENTS ||--o{ ENROLLMENTS : "registers"
    COURSES ||--o{ ENROLLMENTS : "contains"
    ACADEMIC_TERMS ||--o{ ENROLLMENTS : "schedules"
    ENROLLMENTS ||--|| FEE_INVOICES : "generates"
    FEE_INVOICES ||--o{ PAYMENTS : "settles"

    DEPARTMENTS {
        int department_id PK
        varchar code UK
        varchar name
        varchar head_name
        tinyint is_active
    }
    ACADEMIC_TERMS {
        int term_id PK
        varchar code UK
        varchar name
        date start_date
        date end_date
        date fee_due_date
        tinyint is_active
    }
    COURSES {
        int course_id PK
        varchar course_code UK
        varchar title
        int department_id FK
        tinyint credits
        decimal tuition_fee
        smallint max_capacity
    }
    STUDENTS {
        int student_id PK
        varchar student_code UK
        varchar full_name
        varchar email UK
        varchar phone
        varchar city
        int department_id FK
        enum status
    }
    ENROLLMENTS {
        int enrollment_id PK
        int student_id FK
        int course_id FK
        int term_id FK
        enum status
        timestamp enrolled_at
    }
    FEE_INVOICES {
        int invoice_id PK
        varchar invoice_number UK
        int enrollment_id FK
        decimal base_amount
        decimal discount_amount
        decimal tax_amount
        decimal total_amount
        date due_date
        enum status
    }
    PAYMENTS {
        int payment_id PK
        varchar receipt_number UK
        int invoice_id FK
        decimal amount
        enum payment_method
        varchar transaction_ref
        enum payment_status
        timestamp paid_at
        varchar recorded_by
    }
    AUDIT_LOGS {
        bigint log_id PK
        varchar entity_type
        varchar entity_id
        varchar action
        varchar summary
        varchar actor_email
        json old_data
        json new_data
        timestamp created_at
    }
```

## Exporting a `.mwb` File in MySQL Workbench

1. Run `database/mysql/01_schema.sql`, `02_triggers_and_procedures.sql`, and `03_views.sql` on your local MySQL 8 instance.
2. Open **MySQL Workbench** → **Database → Reverse Engineer...** (`Ctrl+R`).
3. Select the `student_fee_db` schema and auto-place tables.
4. Save the diagram as `docs/student_fee_db.mwb` or export PNG/PDF directly for your portfolio.
