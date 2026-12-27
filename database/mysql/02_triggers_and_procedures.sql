-- VidyaLedger: Stored Procedures & Triggers (MySQL 8+)
USE student_fee_db;

DELIMITER $$

-- Prevent hard deletion of settled payment receipts (financial immutability)
CREATE TRIGGER trg_payments_prevent_delete
BEFORE DELETE ON payments
FOR EACH ROW
BEGIN
  IF OLD.payment_status IN ('SUCCESS', 'REFUNDED') THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Financial payments cannot be deleted; issue a REFUNDED status update instead.';
  END IF;
END$$

-- Audit fee invoice status/discount updates
CREATE TRIGGER trg_invoices_audit_update
AFTER UPDATE ON fee_invoices
FOR EACH ROW
BEGIN
  IF OLD.status <> NEW.status OR OLD.discount_amount <> NEW.discount_amount THEN
    INSERT INTO audit_logs (entity_type, entity_id, action, summary, actor_email, old_data, new_data)
    VALUES (
      'fee_invoice',
      NEW.invoice_number,
      'INVOICE_UPDATE',
      CONCAT('Status ', OLD.status, ' -> ', NEW.status, '; discount INR ', OLD.discount_amount, ' -> ', NEW.discount_amount),
      CURRENT_USER(),
      JSON_OBJECT('status', OLD.status, 'discount', OLD.discount_amount, 'total', OLD.total_amount),
      JSON_OBJECT('status', NEW.status, 'discount', NEW.discount_amount, 'total', NEW.total_amount)
    );
  END IF;
END$$

-- Atomic procedure: Enroll student & auto-generate fee invoice
CREATE PROCEDURE sp_enroll_student(
  IN p_student_id INT UNSIGNED,
  IN p_course_id INT UNSIGNED,
  IN p_term_id INT UNSIGNED,
  IN p_discount DECIMAL(12,2),
  IN p_actor VARCHAR(200)
)
BEGIN
  DECLARE v_status VARCHAR(20);
  DECLARE v_fee DECIMAL(12,2);
  DECLARE v_cap INT;
  DECLARE v_enrolled INT;
  DECLARE v_due DATE;
  DECLARE v_enr_id INT UNSIGNED;
  DECLARE v_inv_no VARCHAR(32);

  START TRANSACTION;

  SELECT status INTO v_status FROM students WHERE student_id = p_student_id FOR UPDATE;
  IF v_status IS NULL OR v_status <> 'ACTIVE' THEN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only ACTIVE students can be enrolled.';
  END IF;

  SELECT tuition_fee, max_capacity INTO v_fee, v_cap
  FROM courses WHERE course_id = p_course_id AND is_active = 1 FOR UPDATE;

  IF p_discount > v_fee THEN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Discount cannot exceed tuition fee.';
  END IF;

  SELECT COUNT(*) INTO v_enrolled
  FROM enrollments
  WHERE course_id = p_course_id AND term_id = p_term_id AND status IN ('ENROLLED', 'COMPLETED');

  IF v_enrolled >= v_cap THEN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Course capacity reached.';
  END IF;

  SELECT fee_due_date INTO v_due FROM academic_terms WHERE term_id = p_term_id;

  INSERT INTO enrollments (student_id, course_id, term_id, status)
  VALUES (p_student_id, p_course_id, p_term_id, 'ENROLLED');
  SET v_enr_id = LAST_INSERT_ID();

  SET v_inv_no = CONCAT('INV-', YEAR(CURDATE()), '-', LPAD(v_enr_id, 4, '0'));
  INSERT INTO fee_invoices (invoice_number, enrollment_id, base_amount, discount_amount, tax_amount, due_date, status)
  VALUES (v_inv_no, v_enr_id, v_fee, p_discount, 0.00, v_due, IF(v_due < CURDATE(), 'OVERDUE', 'PENDING'));

  INSERT INTO audit_logs (entity_type, entity_id, action, summary, actor_email)
  VALUES ('enrollment', CAST(v_enr_id AS CHAR), 'ENROLL_AND_BILL', CONCAT('Generated invoice ', v_inv_no), p_actor);

  COMMIT;
END$$

-- Atomic procedure: Record payment & prevent overpayment
CREATE PROCEDURE sp_record_payment(
  IN p_invoice_id INT UNSIGNED,
  IN p_amount DECIMAL(12,2),
  IN p_method VARCHAR(20),
  IN p_txn_ref VARCHAR(80),
  IN p_actor VARCHAR(200)
)
BEGIN
  DECLARE v_total DECIMAL(12,2);
  DECLARE v_paid DECIMAL(12,2);
  DECLARE v_due DATE;
  DECLARE v_status VARCHAR(20);
  DECLARE v_rcpt VARCHAR(32);

  START TRANSACTION;

  SELECT total_amount, due_date, status INTO v_total, v_due, v_status
  FROM fee_invoices WHERE invoice_id = p_invoice_id FOR UPDATE;

  IF v_status IS NULL OR v_status = 'CANCELLED' THEN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot pay a cancelled or missing invoice.';
  END IF;

  SELECT COALESCE(SUM(amount), 0.00) INTO v_paid
  FROM payments WHERE invoice_id = p_invoice_id AND payment_status = 'SUCCESS';

  IF p_amount <= 0 OR (v_paid + p_amount) > v_total THEN
    ROLLBACK;
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment amount is invalid or exceeds remaining balance.';
  END IF;

  SET v_rcpt = CONCAT('RCPT-', YEAR(CURDATE()), '-', FLOOR(1000 + RAND() * 8999));
  INSERT INTO payments (receipt_number, invoice_id, amount, payment_method, transaction_ref, payment_status, recorded_by)
  VALUES (v_rcpt, p_invoice_id, p_amount, p_method, p_txn_ref, 'SUCCESS', p_actor);

  SET v_paid = v_paid + p_amount;
  UPDATE fee_invoices
  SET status = CASE
    WHEN v_paid >= v_total THEN 'PAID'
    WHEN v_due < CURDATE() THEN 'OVERDUE'
    ELSE 'PARTIAL'
  END
  WHERE invoice_id = p_invoice_id;

  COMMIT;
END$$

DELIMITER ;
