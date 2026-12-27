from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .auth import DEFAULT_SCHOOL_ID, ensure_default_school
from .firebase_client import get_db


def _iso_days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def _date_offset(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d")


def seed_sample_data(
    actor: dict,
    school_id: str = DEFAULT_SCHOOL_ID,
    school_code: str = "SCH-VPS-001",
    force: bool = False,
) -> dict:
    """Idempotently populate realistic Indian school/college data scoped to a school_id."""
    db = get_db()
    ensure_default_school(db, actor)

    meta_ref = db.collection("system_meta").document("bootstrap")
    if school_id == DEFAULT_SCHOOL_ID:
        meta_snap = meta_ref.get()
        meta = meta_snap.to_dict() if meta_snap.exists else {}
        if meta.get("seeded") and not force:
            return {"seeded": False, "message": "Sample data is already loaded for this school."}
        existing_depts = list(db.collection("departments").limit(1).stream())
        if existing_depts and not force:
            meta_ref.set({"seeded": True, "seededAt": _iso_days_ago(0)}, merge=True)
            return {"seeded": False, "message": "Default school already contains records."}
        prefix = ""
        code_tag = "VPS"
    else:
        existing_depts = list(
            db.collection("departments").where("schoolId", "==", school_id).limit(1).stream()
        )
        if existing_depts and not force:
            return {"seeded": False, "message": "School already contains records."}
        prefix = f"{school_id}-"
        code_tag = "".join(ch for ch in school_code.upper() if ch.isalnum())[-4:] or "SCH"

    now_str = _iso_days_ago(0)

    departments = [
        {"id": f"{prefix}dept-sci", "code": "SCI", "name": "Science & Computing", "headName": "Dr. Rajeshwar Rao"},
        {"id": f"{prefix}dept-com", "code": "COM", "name": "Commerce & Economics", "headName": "Prof. Arvind Kulkarni"},
        {"id": f"{prefix}dept-hum", "code": "HUM", "name": "Humanities & Languages", "headName": "Dr. Meenakshi Sundaram"},
        {"id": f"{prefix}dept-pri", "code": "PRI", "name": "Primary & Middle Wing", "headName": "Ms. Sunita Deshpande"},
    ]

    terms = [
        {
            "id": f"{prefix}term-2026-t1",
            "code": "2026-TERM1",
            "name": "Term 1 · 2026–27 (Apr–Sep)",
            "startDate": "2026-04-06",
            "endDate": "2026-09-28",
            "feeDueDate": _date_offset(-35),
            "isActive": False,
        },
        {
            "id": f"{prefix}term-2026-t2",
            "code": "2026-TERM2",
            "name": "Term 2 · 2026–27 (Oct–Mar)",
            "startDate": "2026-10-05",
            "endDate": "2027-03-25",
            "feeDueDate": _date_offset(20),
            "isActive": True,
        },
    ]

    courses = [
        {"id": f"{prefix}crs-g12-sci", "courseCode": "G12-SCI", "title": "Class 12 · PCM + Computer Science", "departmentId": f"{prefix}dept-sci", "credits": 5, "tuitionFee": 42000, "maxCapacity": 40},
        {"id": f"{prefix}crs-g11-sci", "courseCode": "G11-SCI", "title": "Class 11 · PCB + Informatics", "departmentId": f"{prefix}dept-sci", "credits": 5, "tuitionFee": 39000, "maxCapacity": 38},
        {"id": f"{prefix}crs-g12-com", "courseCode": "G12-COM", "title": "Class 12 · Commerce & Accountancy", "departmentId": f"{prefix}dept-com", "credits": 5, "tuitionFee": 36000, "maxCapacity": 35},
        {"id": f"{prefix}crs-g11-com", "courseCode": "G11-COM", "title": "Class 11 · Business & Economics", "departmentId": f"{prefix}dept-com", "credits": 5, "tuitionFee": 34500, "maxCapacity": 35},
        {"id": f"{prefix}crs-g10-all", "courseCode": "G10-CORE", "title": "Class 10 · Board Foundation", "departmentId": f"{prefix}dept-hum", "credits": 5, "tuitionFee": 32000, "maxCapacity": 42},
        {"id": f"{prefix}crs-g08-mid", "courseCode": "G08-MID", "title": "Class 8 · Middle School Program", "departmentId": f"{prefix}dept-pri", "credits": 4, "tuitionFee": 26000, "maxCapacity": 40},
        {"id": f"{prefix}crs-g05-pri", "courseCode": "G05-PRI", "title": "Class 5 · Primary Wing", "departmentId": f"{prefix}dept-pri", "credits": 4, "tuitionFee": 22500, "maxCapacity": 36},
    ]

    if school_id == DEFAULT_SCHOOL_ID:
        student_rows = [
            ("STU-001", "Aarav Sharma", "aarav.sharma@vidyapublic.edu.in", "+91 98201 44102", "Pune", "2009-03-14", f"{prefix}dept-sci", "ACTIVE"),
            ("STU-002", "Priya Nair", "priya.nair@vidyapublic.edu.in", "+91 98450 21893", "Kochi", "2009-07-22", f"{prefix}dept-sci", "ACTIVE"),
            ("STU-003", "Rohan Deshmukh", "rohan.deshmukh@vidyapublic.edu.in", "+91 97654 88321", "Mumbai", "2010-11-05", f"{prefix}dept-sci", "ACTIVE"),
            ("STU-004", "Ananya Iyer", "ananya.iyer@vidyapublic.edu.in", "+91 94440 77215", "Chennai", "2009-01-30", f"{prefix}dept-com", "ACTIVE"),
            ("STU-005", "Karthik Reddy", "karthik.reddy@vidyapublic.edu.in", "+91 98661 33490", "Hyderabad", "2010-09-18", f"{prefix}dept-com", "ACTIVE"),
            ("STU-006", "Sneha Verma", "sneha.verma@vidyapublic.edu.in", "+91 99102 65018", "Noida", "2011-05-11", f"{prefix}dept-hum", "ACTIVE"),
            ("STU-007", "Vikram Malhotra", "vikram.malhotra@vidyapublic.edu.in", "+91 98114 90234", "New Delhi", "2011-12-03", f"{prefix}dept-hum", "ACTIVE"),
            ("STU-008", "Divya Menon", "divya.menon@vidyapublic.edu.in", "+91 98802 15678", "Bengaluru", "2013-08-25", f"{prefix}dept-pri", "ACTIVE"),
            ("STU-009", "Siddharth Joshi", "siddharth.joshi@vidyapublic.edu.in", "+91 98290 44123", "Jaipur", "2016-04-09", f"{prefix}dept-pri", "ACTIVE"),
            ("STU-010", "Neha Kulkarni", "neha.kulkarni@vidyapublic.edu.in", "+91 98500 71234", "Nagpur", "2009-02-17", f"{prefix}dept-sci", "ACTIVE"),
            ("STU-011", "Arjun Patel", "arjun.patel@vidyapublic.edu.in", "+91 98250 55412", "Ahmedabad", "2010-06-28", f"{prefix}dept-com", "ACTIVE"),
            ("STU-012", "Ishita Banerjee", "ishita.banerjee@vidyapublic.edu.in", "+91 98300 66219", "Kolkata", "2009-10-12", f"{prefix}dept-sci", "ACTIVE"),
            ("STU-013", "Pranav Gupta", "pranav.gupta@vidyapublic.edu.in", "+91 97170 43210", "Gurugram", "2013-08-04", f"{prefix}dept-pri", "ACTIVE"),
            ("STU-014", "Kavya Krishnan", "kavya.krishnan@vidyapublic.edu.in", "+91 98401 38912", "Coimbatore", "2011-04-19", f"{prefix}dept-hum", "ACTIVE"),
        ]
    else:
        dom = f"{code_tag.lower()}.school.in"
        student_rows = [
            (f"{code_tag}-001", "Aditi Kulkarni", f"aditi.k@{dom}", "+91 98201 11201", "Pune", "2009-05-12", f"{prefix}dept-sci", "ACTIVE"),
            (f"{code_tag}-002", "Vihaan Mehta", f"vihaan.m@{dom}", "+91 98201 11202", "Mumbai", "2010-02-24", f"{prefix}dept-com", "ACTIVE"),
            (f"{code_tag}-003", "Saisha Kapoor", f"saisha.k@{dom}", "+91 98201 11203", "Delhi", "2011-08-19", f"{prefix}dept-hum", "ACTIVE"),
            (f"{code_tag}-004", "Reyansh Nair", f"reyansh.n@{dom}", "+91 98201 11204", "Bengaluru", "2013-11-03", f"{prefix}dept-pri", "ACTIVE"),
            (f"{code_tag}-005", "Anvi Deshpande", f"anvi.d@{dom}", "+91 98201 11205", "Nagpur", "2009-07-08", f"{prefix}dept-sci", "ACTIVE"),
            (f"{code_tag}-006", "Kabir Joshi", f"kabir.j@{dom}", "+91 98201 11206", "Jaipur", "2016-01-15", f"{prefix}dept-pri", "ACTIVE"),
        ]

    if school_id == DEFAULT_SCHOOL_ID:
        enrollment_specs = [
            ("enr-s1", 1, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t1", 0, "COMPLETED", -45, [(1.0, True, "UPI", 62, "SUCCESS")]),
            ("enr-s2", 1, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t2", 4000, "ENROLLED", 20, [(20000, False, "UPI", 12, "SUCCESS")]),
            ("enr-s3", 2, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t1", 2000, "COMPLETED", -45, [(1.0, True, "BANK_TRANSFER", 58, "SUCCESS")]),
            ("enr-s4", 2, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t2", 0, "ENROLLED", 20, [(1.0, True, "UPI", 8, "SUCCESS")]),
            ("enr-s5", 3, f"{prefix}crs-g11-sci", f"{prefix}term-2026-t1", 0, "ENROLLED", -52, [(15000, False, "CARD", 40, "SUCCESS")]),
            ("enr-s6", 4, f"{prefix}crs-g12-com", f"{prefix}term-2026-t2", 3000, "ENROLLED", 20, [(18000, False, "UPI", 10, "SUCCESS")]),
            ("enr-s7", 5, f"{prefix}crs-g11-com", f"{prefix}term-2026-t1", 0, "ENROLLED", -65, [(10000, False, "CASH", 55, "SUCCESS")]),
            ("enr-s8", 6, f"{prefix}crs-g10-all", f"{prefix}term-2026-t1", 0, "COMPLETED", -45, [(1.0, True, "BANK_TRANSFER", 60, "SUCCESS")]),
            ("enr-s9", 6, f"{prefix}crs-g10-all", f"{prefix}term-2026-t2", 0, "ENROLLED", 20, []),
            ("enr-s10", 7, f"{prefix}crs-g10-all", f"{prefix}term-2026-t1", 0, "ENROLLED", -24, [(12000, False, "CHEQUE", 18, "SUCCESS")]),
            ("enr-s11", 8, f"{prefix}crs-g08-mid", f"{prefix}term-2026-t2", 2500, "ENROLLED", 20, [(1.0, True, "UPI", 5, "SUCCESS")]),
            ("enr-s12", 9, f"{prefix}crs-g05-pri", f"{prefix}term-2026-t2", 0, "ENROLLED", -12, []),
            ("enr-s13", 10, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t2", 0, "ENROLLED", 20, [(22000, False, "BANK_TRANSFER", 9, "SUCCESS")]),
            ("enr-s14", 11, f"{prefix}crs-g11-com", f"{prefix}term-2026-t2", 0, "ENROLLED", 20, [(1.0, True, "UPI", 3, "SUCCESS")]),
            ("enr-s15", 12, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t1", 5000, "COMPLETED", -45, [(1.0, True, "CARD", 70, "SUCCESS")]),
            ("enr-s16", 13, f"{prefix}crs-g08-mid", f"{prefix}term-2026-t1", 0, "DROPPED", -45, [(26000, False, "UPI", 50, "REFUNDED")]),
            ("enr-s17", 14, f"{prefix}crs-g10-all", f"{prefix}term-2026-t2", 0, "ENROLLED", -8, []),
        ]
    else:
        enrollment_specs = [
            (f"{prefix}enr-1", 1, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t2", 2000, "ENROLLED", 20, [(20000, False, "UPI", 6, "SUCCESS")]),
            (f"{prefix}enr-2", 2, f"{prefix}crs-g11-com", f"{prefix}term-2026-t2", 0, "ENROLLED", 20, [(1.0, True, "BANK_TRANSFER", 11, "SUCCESS")]),
            (f"{prefix}enr-3", 3, f"{prefix}crs-g10-all", f"{prefix}term-2026-t2", 0, "ENROLLED", -15, [(10000, False, "CARD", 20, "SUCCESS")]),
            (f"{prefix}enr-4", 4, f"{prefix}crs-g08-mid", f"{prefix}term-2026-t2", 0, "ENROLLED", 20, []),
            (f"{prefix}enr-5", 5, f"{prefix}crs-g12-sci", f"{prefix}term-2026-t1", 0, "COMPLETED", -40, [(1.0, True, "UPI", 55, "SUCCESS")]),
            (f"{prefix}enr-6", 6, f"{prefix}crs-g05-pri", f"{prefix}term-2026-t2", 1500, "ENROLLED", 20, [(1.0, True, "CASH", 4, "SUCCESS")]),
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
            "schoolId": school_id,
            "code": d["code"],
            "name": d["name"],
            "headName": d["headName"],
            "isActive": True,
            "createdAt": _iso_days_ago(160),
        })
        ops += 1

    for t in terms:
        ref = db.collection("academic_terms").document(t["id"])
        batch.set(ref, {
            "schoolId": school_id,
            "code": t["code"],
            "name": t["name"],
            "startDate": t["startDate"],
            "endDate": t["endDate"],
            "feeDueDate": t["feeDueDate"],
            "isActive": t["isActive"],
            "createdAt": _iso_days_ago(150),
        })
        ops += 1

    for c in courses:
        ref = db.collection("courses").document(c["id"])
        batch.set(ref, {
            "schoolId": school_id,
            "courseCode": c["courseCode"],
            "title": c["title"],
            "departmentId": c["departmentId"],
            "credits": c["credits"],
            "tuitionFee": float(c["tuitionFee"]),
            "maxCapacity": c["maxCapacity"],
            "isActive": True,
            "createdAt": _iso_days_ago(140),
        })
        ops += 1

    for idx, (code, name, email, phone, city, dob, dept_id, st_status) in enumerate(student_rows, start=1):
        sid = f"{prefix}stu-{idx:03d}"
        ref = db.collection("students").document(sid)
        batch.set(ref, {
            "schoolId": school_id,
            "studentCode": code,
            "fullName": name,
            "email": email,
            "phone": phone,
            "city": city,
            "dob": dob,
            "departmentId": dept_id,
            "status": st_status,
            "createdAt": _iso_days_ago(100 - idx),
            "updatedAt": _iso_days_ago(5),
        })
        ops += 1

    pay_counter = 1
    today_str = _date_offset(0)
    for inv_idx, (enr_id, stu_num, crs_id, term_id, discount, enr_status, due_offset, pay_plan) in enumerate(enrollment_specs, start=1):
        sid = f"{prefix}stu-{stu_num:03d}"
        course = course_map[crs_id]
        base_amt = float(course["tuitionFee"])
        disc_amt = float(discount)
        total_amt = round(base_amt - disc_amt, 2)
        due_date = _date_offset(due_offset)
        inv_id = f"{prefix}inv-{inv_idx:03d}"

        enr_ref = db.collection("enrollments").document(enr_id)
        batch.set(enr_ref, {
            "schoolId": school_id,
            "studentId": sid,
            "courseId": crs_id,
            "termId": term_id,
            "status": enr_status,
            "enrolledAt": _iso_days_ago(75 if "t1" in term_id else 22),
            "updatedAt": _iso_days_ago(3),
        })
        ops += 1

        amount_paid = 0.0
        for amt_or_frac, is_frac, method, days_ago, p_status in pay_plan:
            pay_amt = round(total_amt * amt_or_frac, 2) if is_frac else float(amt_or_frac)
            if p_status == "SUCCESS":
                amount_paid = round(amount_paid + pay_amt, 2)
            pay_id = f"{prefix}pay-{pay_counter:04d}"
            receipt_no = f"RCPT-{code_tag}-{pay_counter:04d}"
            txn_prefix = {"UPI": "UPI", "CARD": "CRD", "BANK_TRANSFER": "NEFT", "CASH": "CSH", "CHEQUE": "CHQ"}[method]
            pay_ref = db.collection("payments").document(pay_id)
            batch.set(pay_ref, {
                "schoolId": school_id,
                "receiptNumber": receipt_no,
                "invoiceId": inv_id,
                "studentId": sid,
                "amount": pay_amt,
                "paymentMethod": method,
                "transactionRef": f"{txn_prefix}{260000 + pay_counter * 137}",
                "paymentStatus": p_status,
                "notes": "Fee refunded on withdrawal" if p_status == "REFUNDED" else "School term fee installment",
                "paidAt": _iso_days_ago(days_ago),
                "recordedBy": actor.get("email", "accounts@vidyapublic.edu.in"),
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

        inv_ref = db.collection("fee_invoices").document(inv_id)
        batch.set(inv_ref, {
            "schoolId": school_id,
            "invoiceNumber": f"INV-{code_tag}-{inv_idx:04d}",
            "enrollmentId": enr_id,
            "studentId": sid,
            "courseId": crs_id,
            "termId": term_id,
            "baseAmount": base_amt,
            "discountAmount": disc_amt,
            "taxAmount": 0.0,
            "totalAmount": total_amt,
            "amountPaid": amount_paid,
            "balanceDue": balance_due,
            "dueDate": due_date,
            "status": inv_status,
            "createdAt": _iso_days_ago(75 if "t1" in term_id else 22),
            "updatedAt": _iso_days_ago(2),
        })
        ops += 1
        commit_if_needed()

    batch.set(db.collection("audit_logs").document(), {
        "schoolId": school_id,
        "entityType": "school",
        "entityId": school_id,
        "action": "SEED_LOADED",
        "summary": f"Loaded sample wings, classes, {len(student_rows)} students, and {len(enrollment_specs)} fee invoices for {school_code}.",
        "actorUid": actor.get("uid", "system"),
        "actorEmail": actor.get("email", "system"),
        "createdAt": now_str,
    })
    ops += 1

    if school_id == DEFAULT_SCHOOL_ID:
        batch.set(meta_ref, {"seeded": True, "seededAt": now_str}, merge=True)

    batch.commit()
    return {
        "seeded": True,
        "schoolId": school_id,
        "counts": {
            "departments": len(departments),
            "terms": len(terms),
            "courses": len(courses),
            "students": len(student_rows),
            "enrollments": len(enrollment_specs),
            "payments": pay_counter - 1,
        },
    }
