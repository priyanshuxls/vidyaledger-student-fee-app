from __future__ import annotations

import os
import secrets
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google.cloud import firestore

from .auth import get_current_user, now_iso, require_role, write_audit_log
from .firebase_client import get_db
from .models import (
    CourseCreate,
    CourseUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    EnrollmentCreate,
    EnrollmentUpdate,
    InvoiceUpdate,
    PaymentCreate,
    PaymentRefund,
    RoleUpdate,
    StudentCreate,
    StudentUpdate,
    TermCreate,
    TermUpdate,
)
from .seed import seed_sample_data

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

app = FastAPI(title="VidyaLedger API", version="1.0.0")

# Allow localhost dev origin for Vite proxy / local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _days_between(due_date: str) -> int:
    try:
        due = datetime.strptime(due_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return (now - due).days
    except Exception:
        return 0


def _aging_bucket(days_overdue: int) -> str:
    if days_overdue <= 0:
        return "Current"
    if days_overdue <= 30:
        return "1-30 Days"
    if days_overdue <= 60:
        return "31-60 Days"
    return "60+ Days"


def _compute_invoice_status(total: float, paid: float, due_date: str, current_status: str = "") -> str:
    if current_status == "CANCELLED":
        return "CANCELLED"
    bal = round(max(0.0, total - paid), 2)
    if bal <= 0.0:
        return "PAID"
    if due_date and due_date < _today_str():
        return "OVERDUE"
    if paid > 0:
        return "PARTIAL"
    return "PENDING"


def _docs_map(collection_name: str) -> dict[str, dict]:
    db = get_db()
    out: dict[str, dict] = {}
    for snap in db.collection(collection_name).stream():
        d = snap.to_dict() or {}
        d["id"] = snap.id
        out[snap.id] = d
    return out


# ---------------------------------------------------------------------------
# Health & Current User
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "vidyaledger"}


@app.get("/api/me")
def get_me(user: dict = Depends(get_current_user)):
    # On first-ever admin sign-in, auto-seed Indian sample dataset once
    if user.get("role") == "admin":
        try:
            seed_sample_data(user, force=False)
        except Exception as exc:
            print(f"[warn] auto-seed skipped: {exc}")
    return user


# ---------------------------------------------------------------------------
# Dashboard Analytics
# ---------------------------------------------------------------------------

@app.get("/api/dashboard")
def get_dashboard(
    termId: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    depts = _docs_map("departments")
    terms = _docs_map("academic_terms")
    courses = _docs_map("courses")
    students = _docs_map("students")
    enrollments = _docs_map("enrollments")
    invoices = _docs_map("fee_invoices")
    payments = _docs_map("payments")

    # Filter invoices & enrollments by term if requested
    filtered_enr = [
        e for e in enrollments.values() if not termId or e.get("termId") == termId
    ]
    filtered_inv = [
        i for i in invoices.values() if not termId or i.get("termId") == termId
    ]
    inv_ids = {i["id"] for i in filtered_inv}

    active_students = sum(1 for s in students.values() if s.get("status") == "ACTIVE")
    total_billed = 0.0
    total_collected = 0.0
    total_outstanding = 0.0
    overdue_count = 0
    overdue_amount = 0.0

    aging_buckets = {
        "Current": 0.0,
        "1-30 Days": 0.0,
        "31-60 Days": 0.0,
        "60+ Days": 0.0,
    }
    dept_stats: dict[str, dict] = defaultdict(
        lambda: {"department": "", "code": "", "billed": 0.0, "collected": 0.0, "outstanding": 0.0}
    )
    course_enr_count: dict[str, int] = defaultdict(int)

    for e in filtered_enr:
        if e.get("status") in ("ENROLLED", "COMPLETED"):
            course_enr_count[e.get("courseId", "")] += 1

    for inv in filtered_inv:
        if inv.get("status") == "CANCELLED":
            continue
        tot = float(inv.get("totalAmount", 0))
        paid = float(inv.get("amountPaid", 0))
        bal = round(max(0.0, tot - paid), 2)
        total_billed += tot
        total_collected += paid
        total_outstanding += bal

        crs = courses.get(inv.get("courseId", ""), {})
        dept = depts.get(crs.get("departmentId", ""), {})
        d_code = dept.get("code", "OTHER")
        dept_stats[d_code]["code"] = d_code
        dept_stats[d_code]["department"] = dept.get("name", "Other")
        dept_stats[d_code]["billed"] = round(dept_stats[d_code]["billed"] + tot, 2)
        dept_stats[d_code]["collected"] = round(dept_stats[d_code]["collected"] + paid, 2)
        dept_stats[d_code]["outstanding"] = round(dept_stats[d_code]["outstanding"] + bal, 2)

        if bal > 0:
            days_over = _days_between(inv.get("dueDate", ""))
            bucket = _aging_bucket(days_over)
            aging_buckets[bucket] = round(aging_buckets[bucket] + bal, 2)
            if days_over > 0:
                overdue_count += 1
                overdue_amount += bal

    # Payment method breakdown
    method_totals: dict[str, float] = defaultdict(float)
    enriched_payments = []
    for p in payments.values():
        if p.get("invoiceId") not in inv_ids:
            continue
        if p.get("paymentStatus") == "SUCCESS":
            method_totals[p.get("paymentMethod", "OTHER")] = round(
                method_totals[p.get("paymentMethod", "OTHER")] + float(p.get("amount", 0)), 2
            )
        stu = students.get(p.get("studentId", ""), {})
        inv = invoices.get(p.get("invoiceId", ""), {})
        enriched_payments.append({
            **p,
            "studentName": stu.get("fullName", "Unknown"),
            "studentCode": stu.get("studentCode", ""),
            "invoiceNumber": inv.get("invoiceNumber", ""),
        })
    enriched_payments.sort(key=lambda x: x.get("paidAt", ""), reverse=True)

    # Monthly collection trend
    monthly: dict[str, float] = defaultdict(float)
    for p in payments.values():
        if p.get("invoiceId") in inv_ids and p.get("paymentStatus") == "SUCCESS":
            ym = str(p.get("paidAt", ""))[:7]
            if ym:
                monthly[ym] = round(monthly[ym] + float(p.get("amount", 0)), 2)

    course_fill = []
    for cid, c in courses.items():
        if not c.get("isActive", True):
            continue
        enrolled = course_enr_count.get(cid, 0)
        cap = max(1, int(c.get("maxCapacity", 1)))
        course_fill.append({
            "id": cid,
            "courseCode": c.get("courseCode", ""),
            "title": c.get("title", ""),
            "departmentCode": depts.get(c.get("departmentId", ""), {}).get("code", ""),
            "enrolled": enrolled,
            "capacity": cap,
            "fillPct": round(min(100.0, (enrolled / cap) * 100), 1),
        })
    course_fill.sort(key=lambda x: x["enrolled"], reverse=True)

    collection_rate = round((total_collected / total_billed) * 100, 1) if total_billed > 0 else 0.0

    return {
        "kpis": {
            "activeStudents": active_students,
            "totalStudents": len(students),
            "activeCourses": sum(1 for c in courses.values() if c.get("isActive", True)),
            "totalEnrollments": sum(1 for e in filtered_enr if e.get("status") in ("ENROLLED", "COMPLETED")),
            "totalBilled": round(total_billed, 2),
            "totalCollected": round(total_collected, 2),
            "totalOutstanding": round(total_outstanding, 2),
            "collectionRate": collection_rate,
            "overdueCount": overdue_count,
            "overdueAmount": round(overdue_amount, 2),
        },
        "aging": [{"bucket": k, "amount": v} for k, v in aging_buckets.items()],
        "departmentRevenue": sorted(dept_stats.values(), key=lambda x: x["billed"], reverse=True),
        "paymentMethods": [{"method": k, "amount": v} for k, v in sorted(method_totals.items(), key=lambda x: -x[1])],
        "monthlyTrend": [{"month": k, "collected": v} for k, v in sorted(monthly.items())],
        "courseFill": course_fill[:8],
        "recentPayments": enriched_payments[:8],
        "terms": sorted(terms.values(), key=lambda x: x.get("startDate", ""), reverse=True),
    }


# ---------------------------------------------------------------------------
# Departments
# ---------------------------------------------------------------------------

@app.get("/api/departments")
def list_departments(user: dict = Depends(get_current_user)):
    items = list(_docs_map("departments").values())
    items.sort(key=lambda x: x.get("code", ""))
    return items


@app.post("/api/departments", status_code=status.HTTP_201_CREATED)
def create_department(body: DepartmentCreate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    existing = list(db.collection("departments").where("code", "==", body.code).limit(1).stream())
    if existing:
        raise HTTPException(status_code=409, detail=f"Department code '{body.code}' already exists.")
    ref = db.collection("departments").document()
    doc = {
        "code": body.code,
        "name": body.name.strip(),
        "headName": body.headName.strip(),
        "isActive": True,
        "createdAt": now_iso(),
    }
    ref.set(doc)
    write_audit_log(db, "department", ref.id, "CREATE", f"Created department {body.code} — {body.name}", user)
    return {**doc, "id": ref.id}


@app.patch("/api/departments/{dept_id}")
def update_department(dept_id: str, body: DepartmentUpdate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    ref = db.collection("departments").document(dept_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Department not found.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not updates:
        return {**(snap.to_dict() or {}), "id": dept_id}
    ref.update(updates)
    write_audit_log(db, "department", dept_id, "UPDATE", f"Updated department {dept_id}", user)
    updated = ref.get().to_dict() or {}
    return {**updated, "id": dept_id}


# ---------------------------------------------------------------------------
# Academic Terms
# ---------------------------------------------------------------------------

@app.get("/api/terms")
def list_terms(user: dict = Depends(get_current_user)):
    items = list(_docs_map("academic_terms").values())
    items.sort(key=lambda x: x.get("startDate", ""), reverse=True)
    return items


@app.post("/api/terms", status_code=status.HTTP_201_CREATED)
def create_term(body: TermCreate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    existing = list(db.collection("academic_terms").where("code", "==", body.code).limit(1).stream())
    if existing:
        raise HTTPException(status_code=409, detail=f"Term code '{body.code}' already exists.")
    ref = db.collection("academic_terms").document()
    doc = {
        "code": body.code,
        "name": body.name.strip(),
        "startDate": body.startDate,
        "endDate": body.endDate,
        "feeDueDate": body.feeDueDate,
        "isActive": body.isActive,
        "createdAt": now_iso(),
    }
    ref.set(doc)
    write_audit_log(db, "academic_term", ref.id, "CREATE", f"Created term {body.code} ({body.name})", user)
    return {**doc, "id": ref.id}


@app.patch("/api/terms/{term_id}")
def update_term(term_id: str, body: TermUpdate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    ref = db.collection("academic_terms").document(term_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Academic term not found.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if updates:
        ref.update(updates)
        write_audit_log(db, "academic_term", term_id, "UPDATE", f"Updated term {term_id}", user)
    return {**(ref.get().to_dict() or {}), "id": term_id}


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------

@app.get("/api/courses")
def list_courses(termId: Optional[str] = Query(default=None), user: dict = Depends(get_current_user)):
    depts = _docs_map("departments")
    courses = _docs_map("courses")
    enrollments = _docs_map("enrollments")

    enrolled_counts: dict[str, int] = defaultdict(int)
    for e in enrollments.values():
        if termId and e.get("termId") != termId:
            continue
        if e.get("status") in ("ENROLLED", "COMPLETED"):
            enrolled_counts[e.get("courseId", "")] += 1

    out = []
    for cid, c in courses.items():
        dept = depts.get(c.get("departmentId", ""), {})
        cnt = enrolled_counts.get(cid, 0)
        cap = int(c.get("maxCapacity", 0))
        out.append({
            **c,
            "departmentCode": dept.get("code", ""),
            "departmentName": dept.get("name", ""),
            "enrolledCount": cnt,
            "seatsRemaining": max(0, cap - cnt),
        })
    out.sort(key=lambda x: x.get("courseCode", ""))
    return out


@app.post("/api/courses", status_code=status.HTTP_201_CREATED)
def create_course(body: CourseCreate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    if not db.collection("departments").document(body.departmentId).get().exists:
        raise HTTPException(status_code=400, detail="Referenced department does not exist.")
    existing = list(db.collection("courses").where("courseCode", "==", body.courseCode).limit(1).stream())
    if existing:
        raise HTTPException(status_code=409, detail=f"Course code '{body.courseCode}' already exists.")
    ref = db.collection("courses").document()
    doc = {
        "courseCode": body.courseCode,
        "title": body.title.strip(),
        "departmentId": body.departmentId,
        "credits": body.credits,
        "tuitionFee": round(float(body.tuitionFee), 2),
        "maxCapacity": body.maxCapacity,
        "isActive": True,
        "createdAt": now_iso(),
    }
    ref.set(doc)
    write_audit_log(db, "course", ref.id, "CREATE", f"Added course {body.courseCode} — {body.title} (₹{body.tuitionFee:,.0f})", user)
    return {**doc, "id": ref.id}


@app.patch("/api/courses/{course_id}")
def update_course(course_id: str, body: CourseUpdate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    ref = db.collection("courses").document(course_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Course not found.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if "tuitionFee" in updates:
        updates["tuitionFee"] = round(float(updates["tuitionFee"]), 2)
    if updates:
        ref.update(updates)
        write_audit_log(db, "course", course_id, "UPDATE", f"Updated course {(snap.to_dict() or {}).get('courseCode', course_id)}", user)
    return {**(ref.get().to_dict() or {}), "id": course_id}


@app.delete("/api/courses/{course_id}")
def delete_course(course_id: str, user: dict = Depends(require_role("admin"))):
    db = get_db()
    ref = db.collection("courses").document(course_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Course not found.")
    linked = list(db.collection("enrollments").where("courseId", "==", course_id).limit(1).stream())
    if linked:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete course with existing enrollments. Mark it inactive instead.",
        )
    code = (snap.to_dict() or {}).get("courseCode", course_id)
    ref.delete()
    write_audit_log(db, "course", course_id, "DELETE", f"Deleted course {code}", user)
    return {"deleted": True, "id": course_id}


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------

@app.get("/api/students")
def list_students(
    search: Optional[str] = Query(default=None),
    statusFilter: Optional[str] = Query(default=None, alias="status"),
    departmentId: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    depts = _docs_map("departments")
    students = _docs_map("students")
    enrollments = _docs_map("enrollments")
    invoices = _docs_map("fee_invoices")

    enr_counts: dict[str, int] = defaultdict(int)
    for e in enrollments.values():
        if e.get("status") in ("ENROLLED", "COMPLETED"):
            enr_counts[e.get("studentId", "")] += 1

    billed_map: dict[str, float] = defaultdict(float)
    paid_map: dict[str, float] = defaultdict(float)
    due_map: dict[str, float] = defaultdict(float)
    for inv in invoices.values():
        if inv.get("status") == "CANCELLED":
            continue
        sid = inv.get("studentId", "")
        tot = float(inv.get("totalAmount", 0))
        paid = float(inv.get("amountPaid", 0))
        billed_map[sid] += tot
        paid_map[sid] += paid
        due_map[sid] += max(0.0, tot - paid)

    q = (search or "").strip().lower()
    out = []
    for sid, s in students.items():
        if statusFilter and s.get("status") != statusFilter:
            continue
        if departmentId and s.get("departmentId") != departmentId:
            continue
        if q:
            hay = f"{s.get('studentCode', '')} {s.get('fullName', '')} {s.get('email', '')} {s.get('city', '')}".lower()
            if q not in hay:
                continue
        dept = depts.get(s.get("departmentId", ""), {})
        out.append({
            **s,
            "departmentCode": dept.get("code", ""),
            "departmentName": dept.get("name", ""),
            "enrollmentCount": enr_counts.get(sid, 0),
            "totalBilled": round(billed_map.get(sid, 0.0), 2),
            "totalPaid": round(paid_map.get(sid, 0.0), 2),
            "balanceDue": round(due_map.get(sid, 0.0), 2),
        })
    out.sort(key=lambda x: x.get("studentCode", ""))
    return out


@app.get("/api/students/{student_id}/statement")
def student_statement(student_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    stu_snap = db.collection("students").document(student_id).get()
    if not stu_snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    student = {**(stu_snap.to_dict() or {}), "id": stu_snap.id}
    depts = _docs_map("departments")
    courses = _docs_map("courses")
    terms = _docs_map("academic_terms")

    inv_snaps = db.collection("fee_invoices").where("studentId", "==", student_id).stream()
    pay_snaps = db.collection("payments").where("studentId", "==", student_id).stream()
    enr_snaps = db.collection("enrollments").where("studentId", "==", student_id).stream()

    invoices = []
    tot_billed = 0.0
    tot_paid = 0.0
    tot_due = 0.0
    inv_num_map = {}
    for s in inv_snaps:
        d = {**(s.to_dict() or {}), "id": s.id}
        crs = courses.get(d.get("courseId", ""), {})
        trm = terms.get(d.get("termId", ""), {})
        inv_num_map[s.id] = d.get("invoiceNumber", "")
        if d.get("status") != "CANCELLED":
            tot_billed += float(d.get("totalAmount", 0))
            tot_paid += float(d.get("amountPaid", 0))
            tot_due += max(0.0, float(d.get("totalAmount", 0)) - float(d.get("amountPaid", 0)))
        invoices.append({
            **d,
            "courseCode": crs.get("courseCode", ""),
            "courseTitle": crs.get("title", ""),
            "termCode": trm.get("code", ""),
        })
    invoices.sort(key=lambda x: x.get("createdAt", ""), reverse=True)

    payments = []
    for s in pay_snaps:
        d = {**(s.to_dict() or {}), "id": s.id}
        d["invoiceNumber"] = inv_num_map.get(d.get("invoiceId", ""), "")
        payments.append(d)
    payments.sort(key=lambda x: x.get("paidAt", ""), reverse=True)

    enrollments = []
    for s in enr_snaps:
        d = {**(s.to_dict() or {}), "id": s.id}
        crs = courses.get(d.get("courseId", ""), {})
        trm = terms.get(d.get("termId", ""), {})
        enrollments.append({
            **d,
            "courseCode": crs.get("courseCode", ""),
            "courseTitle": crs.get("title", ""),
            "termCode": trm.get("code", ""),
        })

    dept = depts.get(student.get("departmentId", ""), {})
    return {
        "student": {**student, "departmentCode": dept.get("code", ""), "departmentName": dept.get("name", "")},
        "summary": {
            "totalBilled": round(tot_billed, 2),
            "totalPaid": round(tot_paid, 2),
            "balanceDue": round(tot_due, 2),
        },
        "enrollments": enrollments,
        "invoices": invoices,
        "payments": payments,
    }


@app.post("/api/students", status_code=status.HTTP_201_CREATED)
def create_student(body: StudentCreate, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    if not db.collection("departments").document(body.departmentId).get().exists:
        raise HTTPException(status_code=400, detail="Referenced department does not exist.")
    if list(db.collection("students").where("studentCode", "==", body.studentCode).limit(1).stream()):
        raise HTTPException(status_code=409, detail=f"Student code '{body.studentCode}' already exists.")
    email_lower = body.email.lower()
    if list(db.collection("students").where("email", "==", email_lower).limit(1).stream()):
        raise HTTPException(status_code=409, detail=f"Student email '{email_lower}' is already registered.")
    ts = now_iso()
    ref = db.collection("students").document()
    doc = {
        "studentCode": body.studentCode,
        "fullName": body.fullName.strip(),
        "email": email_lower,
        "phone": body.phone.strip(),
        "city": body.city.strip(),
        "dob": body.dob.strip(),
        "departmentId": body.departmentId,
        "status": body.status,
        "createdAt": ts,
        "updatedAt": ts,
    }
    ref.set(doc)
    write_audit_log(db, "student", ref.id, "CREATE", f"Registered student {body.studentCode} — {body.fullName}", user)
    return {**doc, "id": ref.id}


@app.patch("/api/students/{student_id}")
def update_student(student_id: str, body: StudentUpdate, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    ref = db.collection("students").document(student_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if "departmentId" in updates:
        if not db.collection("departments").document(updates["departmentId"]).get().exists:
            raise HTTPException(status_code=400, detail="Referenced department does not exist.")
    if updates:
        updates["updatedAt"] = now_iso()
        ref.update(updates)
        write_audit_log(db, "student", student_id, "UPDATE", f"Updated student {(snap.to_dict() or {}).get('studentCode', student_id)}", user)
    return {**(ref.get().to_dict() or {}), "id": student_id}


@app.delete("/api/students/{student_id}")
def delete_student(student_id: str, user: dict = Depends(require_role("admin"))):
    db = get_db()
    ref = db.collection("students").document(student_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    # Enforce RESTRICT rule for financial integrity
    if list(db.collection("fee_invoices").where("studentId", "==", student_id).limit(1).stream()):
        raise HTTPException(
            status_code=409,
            detail="Cannot delete student with fee invoice history. Change status to WITHDRAWN instead.",
        )
    if list(db.collection("enrollments").where("studentId", "==", student_id).limit(1).stream()):
        raise HTTPException(
            status_code=409,
            detail="Cannot delete student with active enrollments. Change status to WITHDRAWN instead.",
        )
    code = (snap.to_dict() or {}).get("studentCode", student_id)
    ref.delete()
    write_audit_log(db, "student", student_id, "DELETE", f"Deleted student record {code}", user)
    return {"deleted": True, "id": student_id}


# ---------------------------------------------------------------------------
# Enrollments (transactional, mirrors sp_enroll_student)
# ---------------------------------------------------------------------------

@app.get("/api/enrollments")
def list_enrollments(termId: Optional[str] = Query(default=None), user: dict = Depends(get_current_user)):
    students = _docs_map("students")
    courses = _docs_map("courses")
    terms = _docs_map("academic_terms")
    enrollments = _docs_map("enrollments")
    out = []
    for eid, e in enrollments.items():
        if termId and e.get("termId") != termId:
            continue
        s = students.get(e.get("studentId", ""), {})
        c = courses.get(e.get("courseId", ""), {})
        t = terms.get(e.get("termId", ""), {})
        out.append({
            **e,
            "studentCode": s.get("studentCode", ""),
            "studentName": s.get("fullName", "Unknown"),
            "courseCode": c.get("courseCode", ""),
            "courseTitle": c.get("title", "Unknown"),
            "termCode": t.get("code", ""),
        })
    out.sort(key=lambda x: x.get("enrolledAt", ""), reverse=True)
    return out


@app.post("/api/enrollments", status_code=status.HTTP_201_CREATED)
def enroll_student(body: EnrollmentCreate, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    stu_ref = db.collection("students").document(body.studentId)
    crs_ref = db.collection("courses").document(body.courseId)
    trm_ref = db.collection("academic_terms").document(body.termId)

    stu_snap = stu_ref.get()
    crs_snap = crs_ref.get()
    trm_snap = trm_ref.get()
    if not stu_snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    if not crs_snap.exists:
        raise HTTPException(status_code=404, detail="Course not found.")
    if not trm_snap.exists:
        raise HTTPException(status_code=404, detail="Academic term not found.")

    stu = stu_snap.to_dict() or {}
    crs = crs_snap.to_dict() or {}
    trm = trm_snap.to_dict() or {}

    if stu.get("status") != "ACTIVE":
        raise HTTPException(status_code=400, detail="Only ACTIVE students can be enrolled in courses.")

    # Duplicate check
    dup_q = (
        db.collection("enrollments")
        .where("studentId", "==", body.studentId)
        .where("courseId", "==", body.courseId)
        .where("termId", "==", body.termId)
        .stream()
    )
    for d in dup_q:
        if (d.to_dict() or {}).get("status") != "DROPPED":
            raise HTTPException(
                status_code=409,
                detail=f"{stu.get('fullName')} is already enrolled in {crs.get('courseCode')} for {trm.get('code')}.",
            )

    # Capacity check
    active_enr = (
        db.collection("enrollments")
        .where("courseId", "==", body.courseId)
        .where("termId", "==", body.termId)
        .stream()
    )
    current_count = sum(1 for d in active_enr if (d.to_dict() or {}).get("status") in ("ENROLLED", "COMPLETED"))
    if current_count >= int(crs.get("maxCapacity", 0)):
        raise HTTPException(status_code=409, detail=f"Course {crs.get('courseCode')} has reached max capacity ({crs.get('maxCapacity')}).")

    base_amt = round(float(crs.get("tuitionFee", 0)), 2)
    disc_amt = round(float(body.discountAmount), 2)
    if disc_amt > base_amt:
        raise HTTPException(status_code=400, detail="Discount cannot exceed base tuition fee.")
    taxable = base_amt - disc_amt
    tax_amt = round(taxable * (float(body.taxRate) / 100.0), 2)
    total_amt = round(taxable + tax_amt, 2)
    due_date = body.dueDate or trm.get("feeDueDate") or _today_str()
    inv_status = _compute_invoice_status(total_amt, 0.0, due_date)

    ts = now_iso()
    enr_ref = db.collection("enrollments").document()
    inv_ref = db.collection("fee_invoices").document()
    inv_no = f"INV-{datetime.now(timezone.utc).year}-{secrets.randbelow(9000) + 1000}"

    enr_doc = {
        "studentId": body.studentId,
        "courseId": body.courseId,
        "termId": body.termId,
        "status": "ENROLLED",
        "enrolledAt": ts,
        "updatedAt": ts,
    }
    inv_doc = {
        "invoiceNumber": inv_no,
        "enrollmentId": enr_ref.id,
        "studentId": body.studentId,
        "courseId": body.courseId,
        "termId": body.termId,
        "baseAmount": base_amt,
        "discountAmount": disc_amt,
        "taxAmount": tax_amt,
        "totalAmount": total_amt,
        "amountPaid": 0.0,
        "balanceDue": total_amt,
        "dueDate": due_date,
        "status": inv_status,
        "createdAt": ts,
        "updatedAt": ts,
    }

    batch = db.batch()
    batch.set(enr_ref, enr_doc)
    batch.set(inv_ref, inv_doc)
    batch.commit()

    write_audit_log(
        db,
        "enrollment",
        enr_ref.id,
        "ENROLL_AND_BILL",
        f"Enrolled {stu.get('fullName')} in {crs.get('courseCode')} ({trm.get('code')}); generated {inv_no} for ₹{total_amt:,.0f}.",
        user,
    )
    return {"enrollment": {**enr_doc, "id": enr_ref.id}, "invoice": {**inv_doc, "id": inv_ref.id}}


@app.patch("/api/enrollments/{enrollment_id}")
def update_enrollment(enrollment_id: str, body: EnrollmentUpdate, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    ref = db.collection("enrollments").document(enrollment_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    ts = now_iso()
    ref.update({"status": body.status, "updatedAt": ts})

    # If dropped and linked invoice has no paid balance, cancel it automatically
    if body.status == "DROPPED":
        invs = list(db.collection("fee_invoices").where("enrollmentId", "==", enrollment_id).stream())
        for inv_snap in invs:
            inv = inv_snap.to_dict() or {}
            if float(inv.get("amountPaid", 0)) == 0.0 and inv.get("status") != "CANCELLED":
                inv_snap.reference.update({"status": "CANCELLED", "balanceDue": 0.0, "updatedAt": ts})
    write_audit_log(db, "enrollment", enrollment_id, "STATUS_CHANGE", f"Changed enrollment {enrollment_id} status to {body.status}.", user)
    return {**(ref.get().to_dict() or {}), "id": enrollment_id}


# ---------------------------------------------------------------------------
# Fee Invoices
# ---------------------------------------------------------------------------

@app.get("/api/invoices")
def list_invoices(
    statusFilter: Optional[str] = Query(default=None, alias="status"),
    termId: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    students = _docs_map("students")
    courses = _docs_map("courses")
    terms = _docs_map("academic_terms")
    depts = _docs_map("departments")
    invoices = _docs_map("fee_invoices")

    q = (search or "").strip().lower()
    out = []
    for iid, inv in invoices.items():
        if termId and inv.get("termId") != termId:
            continue
        if statusFilter and inv.get("status") != statusFilter:
            continue
        stu = students.get(inv.get("studentId", ""), {})
        crs = courses.get(inv.get("courseId", ""), {})
        trm = terms.get(inv.get("termId", ""), {})
        dept = depts.get(crs.get("departmentId", ""), {})
        if q:
            hay = f"{inv.get('invoiceNumber', '')} {stu.get('fullName', '')} {stu.get('studentCode', '')} {crs.get('courseCode', '')}".lower()
            if q not in hay:
                continue
        bal = float(inv.get("balanceDue", 0))
        days_over = _days_between(inv.get("dueDate", "")) if bal > 0 and inv.get("status") != "CANCELLED" else 0
        out.append({
            **inv,
            "studentCode": stu.get("studentCode", ""),
            "studentName": stu.get("fullName", "Unknown"),
            "studentEmail": stu.get("email", ""),
            "courseCode": crs.get("courseCode", ""),
            "courseTitle": crs.get("title", ""),
            "departmentCode": dept.get("code", ""),
            "termCode": trm.get("code", ""),
            "daysOverdue": max(0, days_over),
            "agingBucket": _aging_bucket(days_over) if bal > 0 else "Settled",
        })
    out.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    return out


@app.patch("/api/invoices/{invoice_id}")
def update_invoice(invoice_id: str, body: InvoiceUpdate, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    ref = db.collection("fee_invoices").document(invoice_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    inv = snap.to_dict() or {}
    base = float(inv.get("baseAmount", 0))
    disc = float(body.discountAmount) if body.discountAmount is not None else float(inv.get("discountAmount", 0))
    tax = float(inv.get("taxAmount", 0))
    paid = float(inv.get("amountPaid", 0))
    due_date = body.dueDate or inv.get("dueDate", "")

    if disc > base:
        raise HTTPException(status_code=400, detail="Discount cannot exceed base tuition fee.")
    new_total = round(base - disc + tax, 2)
    if new_total < paid:
        raise HTTPException(status_code=400, detail="Adjusted total cannot be less than amount already paid.")
    if body.status == "CANCELLED" and paid > 0:
        raise HTTPException(status_code=400, detail="Refund payments before cancelling a paid/partial invoice.")

    new_balance = 0.0 if body.status == "CANCELLED" else round(max(0.0, new_total - paid), 2)
    new_status = "CANCELLED" if body.status == "CANCELLED" else _compute_invoice_status(new_total, paid, due_date)
    ts = now_iso()

    updates = {
        "discountAmount": round(disc, 2),
        "totalAmount": new_total,
        "balanceDue": new_balance,
        "dueDate": due_date,
        "status": new_status,
        "updatedAt": ts,
    }
    ref.update(updates)
    write_audit_log(
        db,
        "fee_invoice",
        invoice_id,
        "UPDATE",
        f"Updated invoice {inv.get('invoiceNumber')} (total ₹{new_total:,.0f}, status {new_status}).",
        user,
    )
    return {**inv, **updates, "id": invoice_id}


# ---------------------------------------------------------------------------
# Payments (transactional, mirrors sp_record_payment + immutability trigger)
# ---------------------------------------------------------------------------

@app.get("/api/payments")
def list_payments(
    method: Optional[str] = Query(default=None),
    statusFilter: Optional[str] = Query(default=None, alias="status"),
    user: dict = Depends(get_current_user),
):
    students = _docs_map("students")
    courses = _docs_map("courses")
    invoices = _docs_map("fee_invoices")
    terms = _docs_map("academic_terms")
    payments = _docs_map("payments")

    out = []
    for pid, p in payments.items():
        if method and p.get("paymentMethod") != method:
            continue
        if statusFilter and p.get("paymentStatus") != statusFilter:
            continue
        stu = students.get(p.get("studentId", ""), {})
        inv = invoices.get(p.get("invoiceId", ""), {})
        crs = courses.get(inv.get("courseId", ""), {})
        trm = terms.get(inv.get("termId", ""), {})
        out.append({
            **p,
            "studentCode": stu.get("studentCode", ""),
            "studentName": stu.get("fullName", "Unknown"),
            "studentEmail": stu.get("email", ""),
            "invoiceNumber": inv.get("invoiceNumber", ""),
            "courseCode": crs.get("courseCode", ""),
            "courseTitle": crs.get("title", ""),
            "termCode": trm.get("code", ""),
        })
    out.sort(key=lambda x: x.get("paidAt", ""), reverse=True)
    return out


@app.post("/api/payments", status_code=status.HTTP_201_CREATED)
def record_payment(body: PaymentCreate, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    inv_ref = db.collection("fee_invoices").document(body.invoiceId)
    pay_ref = db.collection("payments").document()
    receipt_no = f"RCPT-{datetime.now(timezone.utc).year}-{secrets.randbelow(9000) + 1000}"

    @firestore.transactional
    def _txn(transaction):
        inv_snap = inv_ref.get(transaction=transaction)
        if not inv_snap.exists:
            raise HTTPException(status_code=404, detail="Invoice not found.")
        inv = inv_snap.to_dict() or {}
        if inv.get("status") == "CANCELLED":
            raise HTTPException(status_code=400, detail="Cannot record payment against a cancelled invoice.")

        total = float(inv.get("totalAmount", 0))
        already_paid = float(inv.get("amountPaid", 0))
        remaining = round(max(0.0, total - already_paid), 2)
        amt = round(float(body.amount), 2)
        if amt <= 0:
            raise HTTPException(status_code=400, detail="Payment amount must be greater than zero.")
        if amt > remaining:
            raise HTTPException(
                status_code=400,
                detail=f"Overpayment blocked: amount ₹{amt:,.2f} exceeds remaining balance ₹{remaining:,.2f}.",
            )

        new_paid = round(already_paid + amt, 2)
        new_bal = round(max(0.0, total - new_paid), 2)
        new_status = _compute_invoice_status(total, new_paid, inv.get("dueDate", ""))
        ts = now_iso()

        txn_ref_str = body.transactionRef.strip() or f"{body.paymentMethod[:3]}{secrets.randbelow(900000) + 100000}"
        pay_doc = {
            "receiptNumber": receipt_no,
            "invoiceId": body.invoiceId,
            "studentId": inv.get("studentId", ""),
            "amount": amt,
            "paymentMethod": body.paymentMethod,
            "transactionRef": txn_ref_str,
            "paymentStatus": "SUCCESS",
            "notes": body.notes.strip() or "Semester tuition payment",
            "paidAt": ts,
            "recordedBy": user.get("email", ""),
        }
        transaction.set(pay_ref, pay_doc)
        transaction.update(inv_ref, {
            "amountPaid": new_paid,
            "balanceDue": new_bal,
            "status": new_status,
            "updatedAt": ts,
        })
        write_audit_log(
            db,
            "payment",
            pay_ref.id,
            "PAYMENT_RECORDED",
            f"Recorded ₹{amt:,.0f} via {body.paymentMethod} ({receipt_no}) on {inv.get('invoiceNumber')} → status {new_status}.",
            user,
            transaction=transaction,
        )
        return pay_doc, {**inv, "amountPaid": new_paid, "balanceDue": new_bal, "status": new_status, "id": body.invoiceId}

    pay_doc, updated_inv = _txn(db.transaction())
    return {"payment": {**pay_doc, "id": pay_ref.id}, "invoice": updated_inv}


@app.post("/api/payments/{payment_id}/refund")
def refund_payment(payment_id: str, body: PaymentRefund, user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    pay_ref = db.collection("payments").document(payment_id)

    @firestore.transactional
    def _txn(transaction):
        pay_snap = pay_ref.get(transaction=transaction)
        if not pay_snap.exists:
            raise HTTPException(status_code=404, detail="Payment not found.")
        pay = pay_snap.to_dict() or {}
        if pay.get("paymentStatus") != "SUCCESS":
            raise HTTPException(status_code=400, detail="Only SUCCESS payments can be refunded.")
        inv_ref = db.collection("fee_invoices").document(pay["invoiceId"])
        inv_snap = inv_ref.get(transaction=transaction)
        if not inv_snap.exists:
            raise HTTPException(status_code=404, detail="Linked invoice not found.")
        inv = inv_snap.to_dict() or {}

        amt = float(pay.get("amount", 0))
        new_paid = round(max(0.0, float(inv.get("amountPaid", 0)) - amt), 2)
        total = float(inv.get("totalAmount", 0))
        new_bal = round(max(0.0, total - new_paid), 2)
        new_status = _compute_invoice_status(total, new_paid, inv.get("dueDate", ""), inv.get("status", ""))
        ts = now_iso()

        transaction.update(pay_ref, {"paymentStatus": "REFUNDED", "notes": body.notes.strip()})
        transaction.update(inv_ref, {"amountPaid": new_paid, "balanceDue": new_bal, "status": new_status, "updatedAt": ts})
        write_audit_log(
            db,
            "payment",
            payment_id,
            "PAYMENT_REFUNDED",
            f"Refunded ₹{amt:,.0f} ({pay.get('receiptNumber')}) on {inv.get('invoiceNumber')}.",
            user,
            transaction=transaction,
        )
        return {**pay, "paymentStatus": "REFUNDED", "notes": body.notes.strip(), "id": payment_id}

    return _txn(db.transaction())


# ---------------------------------------------------------------------------
# Reports (mirrors SQL Views: vw_outstanding_fees, vw_payment_history, vw_course_enrollment_summary)
# ---------------------------------------------------------------------------

@app.get("/api/reports/{report_type}")
def get_report(
    report_type: str,
    termId: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    depts = _docs_map("departments")
    terms = _docs_map("academic_terms")
    courses = _docs_map("courses")
    students = _docs_map("students")
    enrollments = _docs_map("enrollments")
    invoices = _docs_map("fee_invoices")
    payments = _docs_map("payments")

    if report_type == "outstanding":
        rows = []
        for iid, inv in invoices.items():
            if termId and inv.get("termId") != termId:
                continue
            if inv.get("status") == "CANCELLED":
                continue
            bal = round(max(0.0, float(inv.get("totalAmount", 0)) - float(inv.get("amountPaid", 0))), 2)
            if bal <= 0:
                continue
            stu = students.get(inv.get("studentId", ""), {})
            crs = courses.get(inv.get("courseId", ""), {})
            trm = terms.get(inv.get("termId", ""), {})
            days_over = max(0, _days_between(inv.get("dueDate", "")))
            rows.append({
                "invoiceNumber": inv.get("invoiceNumber", ""),
                "studentCode": stu.get("studentCode", ""),
                "studentName": stu.get("fullName", ""),
                "email": stu.get("email", ""),
                "phone": stu.get("phone", ""),
                "courseCode": crs.get("courseCode", ""),
                "termCode": trm.get("code", ""),
                "totalAmount": float(inv.get("totalAmount", 0)),
                "amountPaid": float(inv.get("amountPaid", 0)),
                "balanceDue": bal,
                "dueDate": inv.get("dueDate", ""),
                "daysOverdue": days_over,
                "agingBucket": _aging_bucket(days_over),
                "status": inv.get("status", ""),
            })
        rows.sort(key=lambda x: (-x["daysOverdue"], -x["balanceDue"]))
        return {"report": "outstanding", "rows": rows}

    if report_type == "course-enrollment":
        rows = []
        for cid, c in courses.items():
            dept = depts.get(c.get("departmentId", ""), {})
            c_enr = [e for e in enrollments.values() if e.get("courseId") == cid and (not termId or e.get("termId") == termId) and e.get("status") in ("ENROLLED", "COMPLETED")]
            c_inv = [i for i in invoices.values() if i.get("courseId") == cid and (not termId or i.get("termId") == termId) and i.get("status") != "CANCELLED"]
            billed = round(sum(float(i.get("totalAmount", 0)) for i in c_inv), 2)
            collected = round(sum(float(i.get("amountPaid", 0)) for i in c_inv), 2)
            outstanding = round(max(0.0, billed - collected), 2)
            cap = int(c.get("maxCapacity", 0))
            cnt = len(c_enr)
            rows.append({
                "courseCode": c.get("courseCode", ""),
                "courseTitle": c.get("title", ""),
                "departmentCode": dept.get("code", ""),
                "tuitionFee": float(c.get("tuitionFee", 0)),
                "enrolled": cnt,
                "capacity": cap,
                "seatsLeft": max(0, cap - cnt),
                "totalBilled": billed,
                "totalCollected": collected,
                "outstanding": outstanding,
                "collectionRate": round((collected / billed) * 100, 1) if billed > 0 else 0.0,
            })
        rows.sort(key=lambda x: x["courseCode"])
        return {"report": "course-enrollment", "rows": rows}

    if report_type == "payments":
        rows = []
        for pid, p in payments.items():
            inv = invoices.get(p.get("invoiceId", ""), {})
            if termId and inv.get("termId") != termId:
                continue
            stu = students.get(p.get("studentId", ""), {})
            crs = courses.get(inv.get("courseId", ""), {})
            trm = terms.get(inv.get("termId", ""), {})
            rows.append({
                "receiptNumber": p.get("receiptNumber", ""),
                "invoiceNumber": inv.get("invoiceNumber", ""),
                "studentCode": stu.get("studentCode", ""),
                "studentName": stu.get("fullName", ""),
                "courseCode": crs.get("courseCode", ""),
                "termCode": trm.get("code", ""),
                "amount": float(p.get("amount", 0)),
                "paymentMethod": p.get("paymentMethod", ""),
                "transactionRef": p.get("transactionRef", ""),
                "paymentStatus": p.get("paymentStatus", ""),
                "paidAt": p.get("paidAt", ""),
                "recordedBy": p.get("recordedBy", ""),
            })
        rows.sort(key=lambda x: x.get("paidAt", ""), reverse=True)
        return {"report": "payments", "rows": rows}

    if report_type == "defaulters":
        agg: dict[str, dict] = {}
        for inv in invoices.values():
            if termId and inv.get("termId") != termId:
                continue
            if inv.get("status") == "CANCELLED":
                continue
            bal = round(max(0.0, float(inv.get("totalAmount", 0)) - float(inv.get("amountPaid", 0))), 2)
            days_over = _days_between(inv.get("dueDate", ""))
            if bal <= 0 or days_over <= 0:
                continue
            sid = inv.get("studentId", "")
            stu = students.get(sid, {})
            dept = depts.get(stu.get("departmentId", ""), {})
            entry = agg.setdefault(sid, {
                "studentCode": stu.get("studentCode", ""),
                "studentName": stu.get("fullName", ""),
                "email": stu.get("email", ""),
                "phone": stu.get("phone", ""),
                "departmentCode": dept.get("code", ""),
                "overdueInvoices": 0,
                "maxDaysOverdue": 0,
                "totalOverdue": 0.0,
            })
            entry["overdueInvoices"] += 1
            entry["maxDaysOverdue"] = max(entry["maxDaysOverdue"], days_over)
            entry["totalOverdue"] = round(entry["totalOverdue"] + bal, 2)
        rows = sorted(agg.values(), key=lambda x: -x["totalOverdue"])
        return {"report": "defaulters", "rows": rows}

    raise HTTPException(status_code=404, detail=f"Unknown report type '{report_type}'.")


# ---------------------------------------------------------------------------
# Audit Logs, Users & Role Management, Admin Seed
# ---------------------------------------------------------------------------

@app.get("/api/audit-logs")
def list_audit_logs(user: dict = Depends(require_role("admin", "accountant"))):
    db = get_db()
    snaps = db.collection("audit_logs").order_by("createdAt", direction=firestore.Query.DESCENDING).limit(100).stream()
    out = []
    for s in snaps:
        d = s.to_dict() or {}
        d["id"] = s.id
        out.append(d)
    return out


@app.get("/api/users")
def list_users(user: dict = Depends(require_role("admin"))):
    users = list(_docs_map("users").values())
    users.sort(key=lambda x: x.get("createdAt", ""))
    return users


@app.patch("/api/users/{uid}/role")
def update_user_role(uid: str, body: RoleUpdate, user: dict = Depends(require_role("admin"))):
    db = get_db()
    target_ref = db.collection("users").document(uid)
    snap = target_ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="User not found.")
    target = snap.to_dict() or {}
    if target.get("role") == "admin" and body.role != "admin":
        admins = list(db.collection("users").where("role", "==", "admin").stream())
        if len(admins) <= 1:
            raise HTTPException(status_code=400, detail="Cannot demote the last remaining administrator.")
    target_ref.update({"role": body.role, "updatedAt": now_iso()})
    write_audit_log(
        db,
        "user",
        uid,
        "ROLE_CHANGE",
        f"Changed role for {target.get('email', uid)} from {target.get('role')} to {body.role}.",
        user,
    )
    return {**target, "role": body.role, "id": uid}


@app.post("/api/admin/seed")
def trigger_seed(user: dict = Depends(require_role("admin"))):
    return seed_sample_data(user, force=False)


# ---------------------------------------------------------------------------
# Static Frontend SPA Serving
# ---------------------------------------------------------------------------

if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "API endpoint not found."})
    candidate = (FRONTEND_DIST / full_path).resolve()
    if full_path and candidate.exists() and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST.resolve())):
        return FileResponse(str(candidate))
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return JSONResponse(status_code=200, content={"status": "VidyaLedger API running. Frontend build missing."})
