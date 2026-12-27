-- VidyaLedger: Reporting Views (MySQL 8+)
USE student_fee_db;

CREATE OR REPLACE VIEW vw_student_directory AS
SELECT
  s.student_id,
  s.student_code,
  s.full_name,
  s.email,
  s.phone,
  s.city,
  d.code AS department_code,
  d.name AS department_name,
  s.status,
  COUNT(CASE WHEN e.status IN ('ENROLLED', 'COMPLETED') THEN 1 END) AS active_enrollments
FROM students s
JOIN departments d ON d.department_id = s.department_id
LEFT JOIN enrollments e ON e.student_id = s.student_id
GROUP BY s.student_id, s.student_code, s.full_name, s.email, s.phone, s.city, d.code, d.name, s.status;

CREATE OR REPLACE VIEW vw_outstanding_fees AS
SELECT
  i.invoice_id,
  i.invoice_number,
  s.student_code,
  s.full_name AS student_name,
  s.email,
  s.phone,
  c.course_code,
  t.code AS term_code,
  i.total_amount,
  COALESCE(SUM(CASE WHEN p.payment_status = 'SUCCESS' THEN p.amount ELSE 0 END), 0.00) AS amount_paid,
  (i.total_amount - COALESCE(SUM(CASE WHEN p.payment_status = 'SUCCESS' THEN p.amount ELSE 0 END), 0.00)) AS balance_due,
  i.due_date,
  GREATEST(0, DATEDIFF(CURDATE(), i.due_date)) AS days_overdue,
  CASE
    WHEN DATEDIFF(CURDATE(), i.due_date) <= 0 THEN 'Current'
    WHEN DATEDIFF(CURDATE(), i.due_date) <= 30 THEN '1-30 Days'
    WHEN DATEDIFF(CURDATE(), i.due_date) <= 60 THEN '31-60 Days'
    ELSE '60+ Days'
  END AS aging_bucket,
  i.status
FROM fee_invoices i
JOIN enrollments e ON e.enrollment_id = i.enrollment_id
JOIN students s ON s.student_id = e.student_id
JOIN courses c ON c.course_id = e.course_id
JOIN academic_terms t ON t.term_id = e.term_id
LEFT JOIN payments p ON p.invoice_id = i.invoice_id
WHERE i.status <> 'CANCELLED'
GROUP BY i.invoice_id, i.invoice_number, s.student_code, s.full_name, s.email, s.phone, c.course_code, t.code, i.total_amount, i.due_date, i.status
HAVING balance_due > 0;

CREATE OR REPLACE VIEW vw_course_enrollment_summary AS
SELECT
  c.course_code,
  c.title AS course_title,
  d.code AS department_code,
  t.code AS term_code,
  COUNT(CASE WHEN e.status IN ('ENROLLED', 'COMPLETED') THEN 1 END) AS enrolled_count,
  c.max_capacity,
  GREATEST(0, c.max_capacity - COUNT(CASE WHEN e.status IN ('ENROLLED', 'COMPLETED') THEN 1 END)) AS seats_remaining,
  COALESCE(SUM(CASE WHEN i.status <> 'CANCELLED' THEN i.total_amount ELSE 0 END), 0.00) AS total_billed
FROM courses c
JOIN departments d ON d.department_id = c.department_id
LEFT JOIN enrollments e ON e.course_id = c.course_id
LEFT JOIN academic_terms t ON t.term_id = e.term_id
LEFT JOIN fee_invoices i ON i.enrollment_id = e.enrollment_id
GROUP BY c.course_code, c.title, d.code, t.code, c.max_capacity;

CREATE OR REPLACE VIEW vw_payment_history AS
SELECT
  p.receipt_number,
  i.invoice_number,
  s.student_code,
  s.full_name AS student_name,
  c.course_code,
  t.code AS term_code,
  p.amount,
  p.payment_method,
  p.transaction_ref,
  p.payment_status,
  p.paid_at,
  p.recorded_by
FROM payments p
JOIN fee_invoices i ON i.invoice_id = p.invoice_id
JOIN enrollments e ON e.enrollment_id = i.enrollment_id
JOIN students s ON s.student_id = e.student_id
JOIN courses c ON c.course_id = e.course_id
JOIN academic_terms t ON t.term_id = e.term_id;
