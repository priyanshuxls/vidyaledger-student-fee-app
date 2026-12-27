-- VidyaLedger: Production MySQL 8+ Relational Schema (3NF)
-- Database: student_fee_db

CREATE DATABASE IF NOT EXISTS student_fee_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE student_fee_db;

CREATE TABLE departments (
  department_id   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code            VARCHAR(16) NOT NULL UNIQUE,
  name            VARCHAR(120) NOT NULL,
  head_name       VARCHAR(120) NULL,
  is_active       TINYINT(1) NOT NULL DEFAULT 1,
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE academic_terms (
  term_id         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code            VARCHAR(24) NOT NULL UNIQUE,
  name            VARCHAR(120) NOT NULL,
  start_date      DATE NOT NULL,
  end_date        DATE NOT NULL,
  fee_due_date    DATE NOT NULL,
  is_active       TINYINT(1) NOT NULL DEFAULT 0,
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_term_dates CHECK (end_date > start_date)
) ENGINE=InnoDB;

CREATE TABLE courses (
  course_id       INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  course_code     VARCHAR(24) NOT NULL UNIQUE,
  title           VARCHAR(150) NOT NULL,
  department_id   INT UNSIGNED NOT NULL,
  credits         TINYINT UNSIGNED NOT NULL,
  tuition_fee     DECIMAL(12, 2) NOT NULL,
  max_capacity    SMALLINT UNSIGNED NOT NULL,
  is_active       TINYINT(1) NOT NULL DEFAULT 1,
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_courses_dept FOREIGN KEY (department_id)
    REFERENCES departments(department_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_course_credits CHECK (credits BETWEEN 1 AND 12),
  CONSTRAINT chk_course_fee CHECK (tuition_fee >= 0),
  CONSTRAINT chk_course_cap CHECK (max_capacity >= 1),
  INDEX idx_courses_dept (department_id)
) ENGINE=InnoDB;

CREATE TABLE students (
  student_id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  student_code    VARCHAR(24) NOT NULL UNIQUE,
  full_name       VARCHAR(120) NOT NULL,
  email           VARCHAR(200) NOT NULL UNIQUE,
  phone           VARCHAR(24) NULL,
  city            VARCHAR(80) NULL,
  dob             DATE NULL,
  department_id   INT UNSIGNED NOT NULL,
  status          ENUM('ACTIVE', 'GRADUATED', 'SUSPENDED', 'WITHDRAWN') NOT NULL DEFAULT 'ACTIVE',
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_students_dept FOREIGN KEY (department_id)
    REFERENCES departments(department_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  INDEX idx_students_status (status),
  INDEX idx_students_dept (department_id)
) ENGINE=InnoDB;

CREATE TABLE enrollments (
  enrollment_id   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  student_id      INT UNSIGNED NOT NULL,
  course_id       INT UNSIGNED NOT NULL,
  term_id         INT UNSIGNED NOT NULL,
  status          ENUM('ENROLLED', 'COMPLETED', 'DROPPED', 'WAITLISTED') NOT NULL DEFAULT 'ENROLLED',
  enrolled_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT uq_student_course_term UNIQUE (student_id, course_id, term_id),
  CONSTRAINT fk_enr_student FOREIGN KEY (student_id)
    REFERENCES students(student_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_enr_course FOREIGN KEY (course_id)
    REFERENCES courses(course_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_enr_term FOREIGN KEY (term_id)
    REFERENCES academic_terms(term_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  INDEX idx_enr_course_term_status (course_id, term_id, status),
  INDEX idx_enr_student (student_id)
) ENGINE=InnoDB;

CREATE TABLE fee_invoices (
  invoice_id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  invoice_number  VARCHAR(32) NOT NULL UNIQUE,
  enrollment_id   INT UNSIGNED NOT NULL UNIQUE,
  base_amount     DECIMAL(12, 2) NOT NULL,
  discount_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  tax_amount      DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  total_amount    DECIMAL(12, 2) GENERATED ALWAYS AS (base_amount - discount_amount + tax_amount) STORED,
  due_date        DATE NOT NULL,
  status          ENUM('PENDING', 'PARTIAL', 'PAID', 'OVERDUE', 'CANCELLED') NOT NULL DEFAULT 'PENDING',
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_inv_enrollment FOREIGN KEY (enrollment_id)
    REFERENCES enrollments(enrollment_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_inv_amounts CHECK (base_amount >= 0 AND discount_amount >= 0 AND tax_amount >= 0 AND discount_amount <= base_amount),
  INDEX idx_inv_status_due (status, due_date)
) ENGINE=InnoDB;

CREATE TABLE payments (
  payment_id      INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  receipt_number  VARCHAR(32) NOT NULL UNIQUE,
  invoice_id      INT UNSIGNED NOT NULL,
  amount          DECIMAL(12, 2) NOT NULL,
  payment_method  ENUM('UPI', 'CARD', 'BANK_TRANSFER', 'CASH', 'CHEQUE') NOT NULL,
  transaction_ref VARCHAR(80) NOT NULL,
  payment_status  ENUM('SUCCESS', 'FAILED', 'REFUNDED') NOT NULL DEFAULT 'SUCCESS',
  notes           VARCHAR(300) NULL,
  paid_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  recorded_by     VARCHAR(200) NOT NULL,
  CONSTRAINT fk_pay_invoice FOREIGN KEY (invoice_id)
    REFERENCES fee_invoices(invoice_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_pay_amount CHECK (amount > 0),
  INDEX idx_pay_invoice_status (invoice_id, payment_status),
  INDEX idx_pay_paid_at (paid_at),
  INDEX idx_pay_method (payment_method)
) ENGINE=InnoDB;

CREATE TABLE audit_logs (
  log_id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  entity_type     VARCHAR(40) NOT NULL,
  entity_id       VARCHAR(64) NOT NULL,
  action          VARCHAR(40) NOT NULL,
  summary         VARCHAR(300) NOT NULL,
  actor_email     VARCHAR(200) NOT NULL,
  old_data        JSON NULL,
  new_data        JSON NULL,
  created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_entity (entity_type, entity_id),
  INDEX idx_audit_created (created_at)
) ENGINE=InnoDB;
