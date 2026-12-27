-- VidyaLedger: Sample Indian Dataset & Analytical Reporting Queries
-- Run after 01_schema.sql, 02_triggers_and_procedures.sql, and 03_views.sql
USE student_fee_db;

INSERT INTO departments (code, name, head_name) VALUES
  ('CSE', 'Computer Science & Engineering', 'Dr. Rajeshwar Rao'),
  ('ECE', 'Electronics & Communication', 'Dr. Meenakshi Sundaram'),
  ('MBA', 'School of Management', 'Prof. Arvind Kulkarni'),
  ('BCA', 'Computer Applications', 'Dr. Sunita Deshpande'),
  ('MECH', 'Mechanical Engineering', 'Prof. Vikramjeet Singh');

INSERT INTO academic_terms (code, name, start_date, end_date, fee_due_date, is_active) VALUES
  ('2026-ODD', 'Odd Semester 2026 (Jul-Dec)', '2026-07-15', '2026-12-20', '2026-11-20', 0),
  ('2027-EVEN', 'Even Semester 2027 (Jan-Jun)', '2027-01-05', '2027-05-30', '2027-01-25', 1);

INSERT INTO courses (course_code, title, department_id, credits, tuition_fee, max_capacity) VALUES
  ('CS-301', 'Database Management Systems', 1, 4, 42000.00, 40),
  ('CS-304', 'Cloud & Distributed Computing', 1, 4, 48000.00, 35),
  ('EC-205', 'Embedded Systems & IoT', 2, 4, 38500.00, 30),
  ('MB-102', 'Financial Accounting & Analytics', 3, 3, 65000.00, 35),
  ('BC-110', 'Full-Stack Web Engineering', 4, 4, 32000.00, 40);

INSERT INTO students (student_code, full_name, email, phone, city, dob, department_id, status) VALUES
  ('STU-2026-001', 'Aarav Sharma', 'aarav.sharma@vidya.edu.in', '+91 98201 44102', 'Pune', '2004-03-14', 1, 'ACTIVE'),
  ('STU-2026-002', 'Priya Nair', 'priya.nair@vidya.edu.in', '+91 98450 21893', 'Kochi', '2004-07-22', 1, 'ACTIVE'),
  ('STU-2026-003', 'Rohan Deshmukh', 'rohan.deshmukh@vidya.edu.in', '+91 97654 88321', 'Mumbai', '2003-11-05', 1, 'ACTIVE'),
  ('STU-2026-004', 'Karthik Reddy', 'karthik.reddy@vidya.edu.in', '+91 98661 33490', 'Hyderabad', '2003-09-18', 2, 'ACTIVE'),
  ('STU-2026-005', 'Sneha Verma', 'sneha.verma@vidya.edu.in', '+91 99102 65018', 'Noida', '2004-05-11', 3, 'ACTIVE');

-- Sample operational calls exercising stored procedures
CALL sp_enroll_student(1, 1, 1, 0.00, 'admin@vidya.edu.in');
CALL sp_enroll_student(2, 1, 1, 2000.00, 'admin@vidya.edu.in');
CALL sp_enroll_student(3, 2, 1, 0.00, 'admin@vidya.edu.in');
CALL sp_enroll_student(4, 3, 1, 0.00, 'admin@vidya.edu.in');
CALL sp_enroll_student(5, 4, 2, 5000.00, 'admin@vidya.edu.in');

CALL sp_record_payment(1, 42000.00, 'UPI', 'UPI260137', 'accounts@vidya.edu.in');
CALL sp_record_payment(2, 40000.00, 'BANK_TRANSFER', 'NEFT260274', 'accounts@vidya.edu.in');
CALL sp_record_payment(3, 15000.00, 'CARD', 'CRD260411', 'accounts@vidya.edu.in');
CALL sp_record_payment(5, 30000.00, 'UPI', 'UPI260548', 'accounts@vidya.edu.in');

-- 1. Outstanding fees with aging buckets
SELECT * FROM vw_outstanding_fees ORDER BY days_overdue DESC, balance_due DESC;

-- 2. Course-wise enrollment & billed total
SELECT * FROM vw_course_enrollment_summary;

-- 3. Payment mode breakdown using GROUP BY WITH ROLLUP
SELECT
  COALESCE(payment_method, 'TOTAL') AS method,
  COUNT(*) AS txn_count,
  SUM(amount) AS total_collected
FROM payments
WHERE payment_status = 'SUCCESS'
GROUP BY payment_method WITH ROLLUP;

-- 4. Top overdue students ranked via window function
SELECT
  student_code,
  student_name,
  SUM(balance_due) AS total_overdue,
  RANK() OVER (ORDER BY SUM(balance_due) DESC) AS overdue_rank
FROM vw_outstanding_fees
WHERE days_overdue > 0
GROUP BY student_code, student_name;

-- 5. Financial reconciliation check (should return 0.00 diff)
SELECT
  (SELECT SUM(total_amount) FROM fee_invoices WHERE status <> 'CANCELLED') AS total_billed,
  (SELECT COALESCE(SUM(amount), 0) FROM payments WHERE payment_status = 'SUCCESS') AS total_collected,
  (SELECT COALESCE(SUM(balance_due), 0) FROM vw_outstanding_fees) AS total_outstanding;
