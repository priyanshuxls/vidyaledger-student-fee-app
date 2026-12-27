from __future__ import annotations

from datetime import datetime, timedelta, timezone

from google.cloud import firestore

from .firebase_client import get_db


def _iso_days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def _date_offset(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d")


def seed_sample_data(actor: dict, force: bool = False) -> dict:
    """Idempotently populate realistic Indian university data (₹ INR, UPI, realistic names)."""
    db = get_db()
    meta_ref = db.collection("system_meta").document("bootstrap")
    meta_snap = meta_ref.get()
    meta = meta_snap.to_dict() if meta_snap.exists else {}

    if meta.get("seeded") and not force:
        return {"seeded": False, "message": "Sample data is already loaded."}

    # Check if departments already exist when not forcing
    if not force:
        existing_depts = list(db.collection("departments").limit(1).stream())
        if existing_depts:
            meta_ref.set({"seeded": True, "seededAt": _iso_days_ago(0)}, merge=True)
            return {"seeded": False, "message": "Database already contains records."}

    now_str = _iso_days_ago(0)

    departments = [
        {"id": "dept-cse", "code": "CSE", "name": "Computer Science & Engineering", "headName": "Dr. Rajeshwar Rao"},
        {"id": "dept-ece", "code": "ECE", "name": "Electronics & Communication", "headName": "Dr. Meenakshi Sundaram"},
        {"id": "dept-mba", "code": "MBA", "name": "School of Management", "headName": "Prof. Arvind Kulkarni"},
        {"id": "dept-bca", "code": "BCA", "name": "Computer Applications", "headName": "Dr. Sunita Deshpande"},
        {"id": "dept-mech", "code": "MECH", "name": "Mechanical Engineering", "headName": "Prof. Vikramjeet Singh"},
    ]

    terms = [
        {
            "id": "term-2026-odd",
            "code": "2026-ODD",
            "name": "Odd Semester 2026 (Jul–Dec)",
            "startDate": "2026-07-15",
            "endDate": "2026-12-20",
            "feeDueDate": _date_offset(-35),
            "isActive": False,
        },
        {
            "id": "term-2027-even",
            "code": "2027-EVEN",
            "name": "Even Semester 2027 (Jan–Jun)",
            "startDate": "2027-01-05",
            "endDate": "2027-05-30",
            "feeDueDate": _date_offset(20),
            "isActive": True,
        },
    ]

    courses = [
        {"id": "crs-cs301", "courseCode": "CS-301", "title": "Database Management Systems", "departmentId": "dept-cse", "credits": 4, "tuitionFee": 42000, "maxCapacity": 40},
        {"id": "crs-cs304", "courseCode": "CS-304", "title": "Cloud & Distributed Computing", "departmentId": "dept-cse", "credits": 4, "tuitionFee": 48000, "maxCapacity": 35},
        {"id": "crs-cs308", "courseCode": "CS-308", "title": "Data Structures & Algorithms", "departmentId": "dept-cse", "credits": 4, "tuitionFee": 40000, "maxCapacity": 45},
        {"id": "crs-ec205", "courseCode": "EC-205", "title": "Embedded Systems & IoT", "departmentId": "dept-ece", "credits": 4, "tuitionFee": 38500, "maxCapacity": 30},
        {"id": "crs-ec310", "courseCode": "EC-310", "title": "VLSI Design Fundamentals", "departmentId": "dept-ece", "credits": 3, "tuitionFee": 41000, "maxCapacity": 28},
        {"id": "crs-mb102", "courseCode": "MB-102", "title": "Financial Accounting & Analytics", "departmentId": "dept-mba", "credits": 3, "tuitionFee": 65000, "maxCapacity": 35},
        {"id": "crs-mb204", "courseCode": "MB-204", "title": "Business Intelligence & SQL", "departmentId": "dept-mba", "credits": 3, "tuitionFee": 62000, "maxCapacity": 30},
        {"id": "crs-bc110", "courseCode": "BC-110", "title": "Full-Stack Web Engineering", "departmentId": "dept-bca", "credits": 4, "tuitionFee": 32000, "maxCapacity": 40},
        {"id": "crs-bc212", "courseCode": "BC-212", "title": "Python for Data Science", "departmentId": "dept-bca", "credits": 4, "tuitionFee": 34500, "maxCapacity": 35},
        {"id": "crs-me201", "courseCode": "ME-201", "title": "CAD/CAM & Automation", "departmentId": "dept-mech", "credits": 4, "tuitionFee": 36000, "maxCapacity": 30},
    ]

    student_rows = [
        ("STU-2026-001", "Aarav Sharma", "aarav.sharma@vidya.edu.in", "+91 98201 44102", "Pune", "2004-03-14", "dept-cse", "ACTIVE"),
        ("STU-2026-002", "Priya Nair", "priya.nair@vidya.edu.in", "+91 98450 21893", "Kochi", "2004-07-22", "dept-cse", "ACTIVE"),
        ("STU-2026-003", "Rohan Deshmukh", "rohan.deshmukh@vidya.edu.in", "+91 97654 88321", "Mumbai", "2003-11-05", "dept-cse", "ACTIVE"),
        ("STU-2026-004", "Ananya Iyer", "ananya.iyer@vidya.edu.in", "+91 94440 77215", "Chennai", "2004-01-30", "dept-cse", "ACTIVE"),
        ("STU-2026-005", "Karthik Reddy", "karthik.reddy@vidya.edu.in", "+91 98661 33490", "Hyderabad", "2003-09-18", "dept-ece", "ACTIVE"),
        ("STU-2026-006", "Sneha Verma", "sneha.verma@vidya.edu.in", "+91 99102 65018", "Noida", "2004-05-11", "dept-mba", "ACTIVE"),
        ("STU-2026-007", "Vikram Malhotra", "vikram.malhotra@vidya.edu.in", "+91 98114 90234", "New Delhi", "2002-12-03", "dept-mba", "ACTIVE"),
        ("STU-2026-008", "Divya Menon", "divya.menon@vidya.edu.in", "+91 98802 15678", "Bengaluru", "2004-08-25", "dept-bca", "ACTIVE"),
        ("STU-2026-009", "Siddharth Joshi", "siddharth.joshi@vidya.edu.in", "+91 98290 44123", "Jaipur", "2003-04-09", "dept-mech", "ACTIVE"),
        ("STU-2026-010", "Neha Kulkarni", "neha.kulkarni@vidya.edu.in", "+91 98500 71234", "Nagpur", "2004-02-17", "dept-cse", "ACTIVE"),
        ("STU-2026-011", "Arjun Patel", "arjun.patel@vidya.edu.in", "+91 98250 55412", "Ahmedabad", "2003-06-28", "dept-bca", "ACTIVE"),
        ("STU-2026-012", "Ishita Banerjee", "ishita.banerjee@vidya.edu.in", "+91 98300 66219", "Kolkata", "2004-10-12", "dept-mba", "ACTIVE"),
        ("STU-2026-013", "Pranav Gupta", "pranav.gupta@vidya.edu.in", "+91 97170 43210", "Gurugram", "2003-08-04", "dept-ece", "ACTIVE"),
        ("STU-2026-014", "Kavya Krishnan", "kavya.krishnan@vidya.edu.in", "+91 98401 38912", "Coimbatore", "2004-04-19", "dept-ece", "ACTIVE"),
        ("STU-2026-015", "Manish Tiwari", "manish.tiwari@vidya.edu.in", "+91 94150 92314", "Lucknow", "2003-02-23", "dept-mech", "ACTIVE"),
        ("STU-2026-016", "Pooja Agarwal", "pooja.agarwal@vidya.edu.in", "+91 98260 11890", "Indore", "2004-06-07", "dept-bca", "ACTIVE"),
        ("STU-2026-017", "Aditya Rao", "aditya.rao@vidya.edu.in", "+91 98490 77345", "Visakhapatnam", "2003-10-31", "dept-cse", "ACTIVE"),
        ("STU-2026-018", "Riya Chatterjee", "riya.chatterjee@vidya.edu.in", "+91 98311 45209", "Kolkata", "2004-09-14", "dept-mba", "ACTIVE"),
        ("STU-2026-019", "Harshvardhan Singh", "harsh.singh@vidya.edu.in", "+91 98281 55320", "Udaipur", "2003-05-26", "dept-mech", "SUSPENDED"),
        ("STU-2026-020", "Meera Subramanian", "meera.subramanian@vidya.edu.in", "+91 98455 61209", "Mysuru", "2002-11-11", "dept-cse", "GRADUATED"),
        ("STU-2026-021", "Nikhil Bhatia", "nikhil.bhatia@vidya.edu.in", "+91 98140 88210", "Chandigarh", "2003-07-02", "dept-bca", "ACTIVE"),
        ("STU-2026-022", "Tanvi Sawant", "tanvi.sawant@vidya.edu.in", "+91 98220 33190", "Nashik", "2004-03-28", "dept-ece", "ACTIVE"),
    ]

    # (enrollment_id, student_idx (1-based), course_id, term_id, discount, status, due_offset_days, pay_plan)
    # pay_plan: list of (fraction_or_amount, is_fraction, method, days_ago, status)
    enrollment_specs = [
        ("enr-001", 1, "crs-cs301", "term-2026-odd", 0, "COMPLETED", -45, [(1.0, True, "UPI", 62, "SUCCESS")]),
        ("enr-002", 1, "crs-cs304", "term-2027-even", 4000, "ENROLLED", 20, [(25000, False, "UPI", 12, "SUCCESS")]),
        ("enr-003", 2, "crs-cs301", "term-2026-odd", 2000, "COMPLETED", -45, [(1.0, True, "BANK_TRANSFER", 58, "SUCCESS")]),
        ("enr-004", 2, "crs-cs308", "term-2027-even", 0, "ENROLLED", 20, [(1.0, True, "UPI", 8, "SUCCESS")]),
        ("enr-005", 3, "crs-cs301", "term-2026-odd", 0, "ENROLLED", -52, [(15000, False, "CARD", 40, "SUCCESS")]),
        ("enr-006", 3, "crs-cs304", "term-2027-even", 0, "ENROLLED", -18, []),
        ("enr-007", 4, "crs-cs304", "term-2026-odd", 5000, "COMPLETED", -45, [(1.0, True, "UPI", 70, "SUCCESS")]),
        ("enr-008", 4, "crs-cs308", "term-2027-even", 0, "ENROLLED", 20, [(20000, False, "BANK_TRANSFER", 14, "SUCCESS")]),
        ("enr-009", 5, "crs-ec205", "term-2026-odd", 0, "ENROLLED", -72, [(10000, False, "CASH", 55, "SUCCESS")]),
        ("enr-010", 5, "crs-ec310", "term-2027-even", 0, "ENROLLED", 20, []),
        ("enr-011", 6, "crs-mb102", "term-2026-odd", 5000, "COMPLETED", -45, [(30000, False, "BANK_TRANSFER", 80, "SUCCESS"), (30000, False, "UPI", 48, "SUCCESS")]),
        ("enr-012", 6, "crs-mb204", "term-2027-even", 0, "ENROLLED", 20, [(31000, False, "CARD", 10, "SUCCESS")]),
        ("enr-013", 7, "crs-mb102", "term-2026-odd", 0, "ENROLLED", -65, [(20000, False, "CHEQUE", 60, "SUCCESS"), (15000, False, "CARD", 32, "FAILED")]),
        ("enr-014", 7, "crs-mb204", "term-2027-even", 0, "ENROLLED", 20, []),
        ("enr-015", 8, "crs-bc110", "term-2026-odd", 0, "COMPLETED", -45, [(1.0, True, "UPI", 66, "SUCCESS")]),
        ("enr-016", 8, "crs-bc212", "term-2027-even", 2500, "ENROLLED", 20, [(16000, False, "UPI", 5, "SUCCESS")]),
        ("enr-017", 9, "crs-me201", "term-2026-odd", 0, "ENROLLED", -24, []),
        ("enr-018", 10, "crs-cs301", "term-2026-odd", 0, "COMPLETED", -45, [(1.0, True, "BANK_TRANSFER", 75, "SUCCESS")]),
        ("enr-019", 10, "crs-cs304", "term-2027-even", 0, "ENROLLED", 20, [(1.0, True, "UPI", 3, "SUCCESS")]),
        ("enr-020", 11, "crs-bc110", "term-2026-odd", 0, "COMPLETED", -45, [(1.0, True, "UPI", 50, "SUCCESS")]),
        ("enr-021", 11, "crs-bc212", "term-2027-even", 0, "ENROLLED", -12, [(12000, False, "UPI", 22, "SUCCESS")]),
        ("enr-022", 12, "crs-mb102", "term-2026-odd", 10000, "COMPLETED", -45, [(1.0, True, "BANK_TRANSFER", 85, "SUCCESS")]),
        ("enr-023", 12, "crs-mb204", "term-2027-even", 0, "ENROLLED", 20, [(20000, False, "UPI", 15, "SUCCESS")]),
        ("enr-024", 13, "crs-ec205", "term-2026-odd", 0, "COMPLETED", -45, [(1.0, True, "CARD", 61, "SUCCESS")]),
        ("enr-025", 13, "crs-ec310", "term-2027-even", 2000, "ENROLLED", 20, [(19000, False, "UPI", 9, "SUCCESS")]),
        ("enr-026", 14, "crs-ec205", "term-2026-odd", 0, "COMPLETED", -45, [(1.0, True, "UPI", 53, "SUCCESS")]),
        ("enr-027", 15, "crs-me201", "term-2026-odd", 0, "ENROLLED", -41, [(18000, False, "CASH", 36, "SUCCESS")]),
        ("enr-028", 16, "crs-bc110", "term-2026-odd", 0, "DROPPED", -45, [(32000, False, "UPI", 68, "REFUNDED")]),
        ("enr-029", 16, "crs-bc212", "term-2027-even", 0, "ENROLLED", 20, [(1.0, True, "UPI", 6, "SUCCESS")]),
        ("enr-030", 17, "crs-cs308", "term-2027-even", 3000, "ENROLLED", 20, [(18000, False, "BANK_TRANSFER", 11, "SUCCESS")]),
        ("enr-031", 18, "crs-mb204", "term-2027-even", 0, "ENROLLED", -8, []),
        ("enr-032", 19, "crs-me201", "term-2026-odd", 0, "ENROLLED", -85, []),
        ("enr-033", 20, "crs-cs304", "term-2026-odd", 6000, "COMPLETED", -90, [(1.0, True, "BANK_TRANSFER", 98, "SUCCESS")]),
        ("enr-034", 21, "crs-bc212", "term-2027-even", 0, "ENROLLED", 20, [(1.0, True, "UPI", 2, "SUCCESS")]),
        ("enr-035", 22, "crs-ec310", "term-2027-even", 0, "ENROLLED", 20, [(21000, False, "CARD", 7, "SUCCESS")]),
    ]

    course_map = {c["id"]: c for c in courses}
    batch = db.batch()
    ops = 0

    def commit_if_needed():
        nonlocal batch, ops
        if ops >= 350:
            batch.commit()
            batch = db.batch()
            ops = 0

    for d in departments:
        ref = db.collection("departments").document(d["id"])
        batch.set(ref, {
            "code": d["code"],
            "name": d["name"],
            "headName": d["headName"],
            "isActive": True,
            "createdAt": _iso_days_ago(180),
        })
        ops += 1

    for t in terms:
        ref = db.collection("academic_terms").document(t["id"])
        batch.set(ref, {
            "code": t["code"],
            "name": t["name"],
            "startDate": t["startDate"],
            "endDate": t["endDate"],
            "feeDueDate": t["feeDueDate"],
            "isActive": t["isActive"],
            "createdAt": _iso_days_ago(160),
        })
        ops += 1

    for c in courses:
        ref = db.collection("courses").document(c["id"])
        batch.set(ref, {
            "courseCode": c["courseCode"],
            "title": c["title"],
            "departmentId": c["departmentId"],
            "credits": c["credits"],
            "tuitionFee": float(c["tuitionFee"]),
            "maxCapacity": c["maxCapacity"],
            "isActive": True,
            "createdAt": _iso_days_ago(150),
        })
        ops += 1

    for idx, (code, name, email, phone, city, dob, dept_id, st_status) in enumerate(student_rows, start=1):
        sid = f"stu-{idx:03d}"
        ref = db.collection("students").document(sid)
        batch.set(ref, {
            "studentCode": code,
            "fullName": name,
            "email": email,
            "phone": phone,
            "city": city,
            "dob": dob,
            "departmentId": dept_id,
            "status": st_status,
            "createdAt": _iso_days_ago(120 - idx),
            "updatedAt": _iso_days_ago(10),
        })
        ops += 1

    pay_counter = 1
    today_str = _date_offset(0)
    for inv_idx, (enr_id, stu_num, crs_id, term_id, discount, enr_status, due_offset, pay_plan) in enumerate(enrollment_specs, start=1):
        sid = f"stu-{stu_num:03d}"
        course = course_map[crs_id]
        base_amt = float(course["tuitionFee"])
        disc_amt = float(discount)
        tax_amt = 0.0
        total_amt = round(base_amt - disc_amt + tax_amt, 2)
        due_date = _date_offset(due_offset)

        enr_ref = db.collection("enrollments").document(enr_id)
        batch.set(enr_ref, {
            "studentId": sid,
            "courseId": crs_id,
            "termId": term_id,
            "status": enr_status,
            "enrolledAt": _iso_days_ago(95 if term_id == "term-2026-odd" else 28),
            "updatedAt": _iso_days_ago(5),
        })
        ops += 1

        amount_paid = 0.0
        for amt_or_frac, is_frac, method, days_ago, p_status in pay_plan:
            pay_amt = round(total_amt * amt_or_frac, 2) if is_frac else float(amt_or_frac)
            if p_status == "SUCCESS":
                amount_paid = round(amount_paid + pay_amt, 2)
            pay_id = f"pay-{pay_counter:04d}"
            receipt_no = f"RCPT-2026-{pay_counter:04d}"
            txn_prefix = {"UPI": "UPI", "CARD": "CRD", "BANK_TRANSFER": "NEFT", "CASH": "CSH", "CHEQUE": "CHQ"}[method]
            pay_ref = db.collection("payments").document(pay_id)
            batch.set(pay_ref, {
                "receiptNumber": receipt_no,
                "invoiceId": f"inv-{inv_idx:03d}",
                "studentId": sid,
                "amount": pay_amt,
                "paymentMethod": method,
                "transactionRef": f"{txn_prefix}{260000 + pay_counter * 137}",
                "paymentStatus": p_status,
                "notes": "Fee refunded on course drop" if p_status == "REFUNDED" else ("Gateway declined" if p_status == "FAILED" else "Semester tuition installment"),
                "paidAt": _iso_days_ago(days_ago),
                "recordedBy": actor.get("email", "accounts@vidya.edu.in"),
            })
            ops += 1
            pay_counter += 1
            commit_if_needed()

        balance_due = round(max(0.0, total_amt - amount_paid), 2)
        if enr_status == "DROPPED":
            inv_status = "CANCELLED"
            balance_due = 0.0
        elif balance_due <= 0.0:
            inv_status = "PAID"
        elif due_date < today_str:
            inv_status = "OVERDUE"
        elif amount_paid > 0:
            inv_status = "PARTIAL"
        else:
            inv_status = "PENDING"

        inv_ref = db.collection("fee_invoices").document(f"inv-{inv_idx:03d}")
        batch.set(inv_ref, {
            "invoiceNumber": f"INV-2026-{inv_idx:04d}",
            "enrollmentId": enr_id,
            "studentId": sid,
            "courseId": crs_id,
            "termId": term_id,
            "baseAmount": base_amt,
            "discountAmount": disc_amt,
            "taxAmount": tax_amt,
            "totalAmount": total_amt,
            "amountPaid": amount_paid,
            "balanceDue": balance_due,
            "dueDate": due_date,
            "status": inv_status,
            "createdAt": _iso_days_ago(95 if term_id == "term-2026-odd" else 28),
            "updatedAt": _iso_days_ago(2),
        })
        ops += 1
        commit_if_needed()

    sample_audits = [
        ("system", "bootstrap", "SEED_LOADED", "Initial academic catalog, 22 students, 35 enrollments, and fee ledger loaded.", 1),
        ("fee_invoice", "inv-028", "INVOICE_CANCELLED", "Invoice INV-2026-0028 cancelled following course drop and UPI refund.", 15),
        ("payment", "pay-0025", "PAYMENT_RECORDED", "Recorded ₹16,000 via UPI for Divya Menon (INV-2026-0016).", 5),
        ("payment", "pay-0032", "PAYMENT_RECORDED", "Recorded ₹34,500 via UPI for Nikhil Bhatia (INV-2026-0034).", 2),
    ]
    for et, eid, act, summ, d_ago in sample_audits:
        ref = db.collection("audit_logs").document()
        batch.set(ref, {
            "entityType": et,
            "entityId": eid,
            "action": act,
            "summary": summ,
            "actorUid": actor.get("uid", "system"),
            "actorEmail": actor.get("email", "system"),
            "createdAt": _iso_days_ago(d_ago),
        })
        ops += 1

    batch.set(meta_ref, {"seeded": True, "seededAt": now_str}, merge=True)
    batch.commit()

    return {
        "seeded": True,
        "counts": {
            "departments": len(departments),
            "terms": len(terms),
            "courses": len(courses),
            "students": len(student_rows),
            "enrollments": len(enrollment_specs),
            "payments": pay_counter - 1,
        },
    }
