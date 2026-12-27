from __future__ import annotations

import re
import secrets
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google.cloud import firestore

from .auth import (
    DEFAULT_SCHOOL_ID,
    ensure_default_school,
    get_current_user,
    now_iso,
    require_role,
    resolve_school_id,
    is_platform_admin,
    user_can_access_school,
    user_owns_school,
    write_audit_log,
)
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
    SchoolCreate,
    StaffInviteCreate,
    SchoolUpdate,
    StudentCreate,
    StudentUpdate,
    TermCreate,
    TermUpdate,
)
from .seed import seed_sample_data

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

app = FastAPI(title="EduPal API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-School-Id"],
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


def _slug_school_id(code: str) -> str:
    cleaned = re.sub(r"[^a-z0-9-]+", "-", code.lower()).strip("-")
    return f"sch-{cleaned}"


def _school_docs_map(collection_name: str, school_id: str) -> dict[str, dict]:
    """Return documents belonging to a school; legacy records without schoolId belong to DEFAULT_SCHOOL_ID."""
    db = get_db()
    out: dict[str, dict] = {}
    for snap in db.collection(collection_name).stream():
        d = snap.to_dict() or {}
        doc_school = d.get("schoolId") or DEFAULT_SCHOOL_ID
        if doc_school != school_id:
            continue
        d["id"] = snap.id
        d["schoolId"] = doc_school
        out[snap.id] = d
    return out


# ---------------------------------------------------------------------------
# Health & Current User
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "edupal"}


@app.get("/api/me")
def get_me(user: dict = Depends(get_current_user)):
    db = get_db()
    ensure_default_school(db, user)
    if user.get("role") == "admin":
        try:
            seed_sample_data(user, school_id=DEFAULT_SCHOOL_ID, school_code="SCH-VPS-001", force=False)
        except Exception as exc:
            print(f"[warn] auto-seed skipped: {exc}")
    return user


# ---------------------------------------------------------------------------
# Schools Registry (Multi-School / School ID Management)
# ---------------------------------------------------------------------------

@app.get("/api/schools")
def list_schools(user: dict = Depends(get_current_user)):
    db = get_db()
    ensure_default_school(db, user)
    students_by_school: dict[str, int] = defaultdict(int)
    courses_by_school: dict[str, int] = defaultdict(int)
    collected_by_school: dict[str, float] = defaultdict(float)
    outstanding_by_school: dict[str, float] = defaultdict(float)

    for snap in db.collection("students").stream():
        sid = (snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID
        students_by_school[sid] += 1
    for snap in db.collection("courses").stream():
        sid = (snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID
        courses_by_school[sid] += 1
    for snap in db.collection("fee_invoices").stream():
        inv = snap.to_dict() or {}
        if inv.get("status") == "CANCELLED":
            continue
        sid = inv.get("schoolId") or DEFAULT_SCHOOL_ID
        collected_by_school[sid] += float(inv.get("amountPaid", 0))
        outstanding_by_school[sid] += max(0.0, float(inv.get("totalAmount", 0)) - float(inv.get("amountPaid", 0)))

    items = []
    for snap in db.collection("schools").stream():
        if not user_can_access_school(user, snap.id):
            continue
        d = snap.to_dict() or {}
        items.append({
            **d,
            "id": snap.id,
            "studentCount": students_by_school.get(snap.id, 0),
            "courseCount": courses_by_school.get(snap.id, 0),
            "totalCollected": round(collected_by_school.get(snap.id, 0.0), 2),
            "totalOutstanding": round(outstanding_by_school.get(snap.id, 0.0), 2),
        })
    items.sort(key=lambda x: (0 if x["id"] == DEFAULT_SCHOOL_ID else 1, x.get("name", "")))
    return items


@app.post("/api/schools", status_code=status.HTTP_201_CREATED)
def create_school(body: SchoolCreate, user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    school_id = _slug_school_id(body.schoolCode)
    if list(db.collection("schools").where("schoolCode", "==", body.schoolCode).limit(1).stream()):
        raise HTTPException(status_code=409, detail=f"School ID '{body.schoolCode}' already exists.")
    ref = db.collection("schools").document(school_id)
    if ref.get().exists:
        school_id = f"{school_id}-{secrets.randbelow(900) + 100}"
        ref = db.collection("schools").document(school_id)

    ts = now_iso()
    doc = {
        "schoolCode": body.schoolCode,
        "name": body.name.strip(),
        "board": body.board,
        "affiliationNo": body.affiliationNo.strip(),
        "principalName": body.principalName.strip(),
        "email": body.email.strip(),
        "phone": body.phone.strip(),
        "address": body.address.strip(),
        "city": body.city.strip(),
        "state": body.state.strip(),
        "academicYear": body.academicYear.strip(),
        "isActive": True,
        "ownerUid": user.get("uid", ""),
        "ownerEmail": user.get("email", ""),
        "createdAt": ts,
        "updatedAt": ts,
        "createdBy": user.get("email", ""),
    }
    ref.set(doc)
    if not is_platform_admin(user):
        u_ref = db.collection("users").document(user["uid"])
        u_snap = u_ref.get()
        cur_ids = list(((u_snap.to_dict() or {}).get("schoolIds") or [])) if u_snap.exists else []
        if school_id not in cur_ids and "*" not in cur_ids:
            cur_ids.append(school_id)
            u_ref.update({"schoolIds": cur_ids, "updatedAt": ts})
    write_audit_log(
        db,
        "school",
        school_id,
        "SCHOOL_CREATED",
        f"Created school {body.schoolCode} — {body.name} ({body.board})",
        user,
        school_id=school_id,
    )
    if body.seedSampleData:
        try:
            seed_sample_data(user, school_id=school_id, school_code=body.schoolCode, force=True)
        except Exception as exc:
            print(f"[warn] school seed failed: {exc}")
    else:
        # Always ensure at least one active academic term for new empty schools
        db.collection("academic_terms").document(f"{school_id}-term-1").set({
            "schoolId": school_id,
            "code": f"{body.academicYear.replace('-', '')}-T1",
            "name": f"Academic Year {body.academicYear}",
            "startDate": "2026-04-01",
            "endDate": "2027-03-31",
            "feeDueDate": "2026-05-15",
            "isActive": True,
            "createdAt": ts,
        })
    return {**doc, "id": school_id}


@app.patch("/api/schools/{school_id}")
def update_school(school_id: str, body: SchoolUpdate, user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    ref = db.collection("schools").document(school_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="School not found.")
    current = snap.to_dict() or {}
    if not user_owns_school(user, current):
        raise HTTPException(status_code=403, detail="Only the school owner or platform admin can modify this school.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not updates:
        return {**current, "id": school_id}

    was_active = bool(current.get("isActive", True))
    if "isActive" in updates and updates["isActive"] is False and was_active:
        all_schools = list(db.collection("schools").stream())
        scoped = all_schools if is_platform_admin(user) else [s for s in all_schools if (s.to_dict() or {}).get("ownerUid") == user.get("uid")]
        active_count = sum(1 for s in scoped if bool((s.to_dict() or {}).get("isActive", True)))
        if active_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot deactivate the last remaining active school.",
            )

    updates["updatedAt"] = now_iso()
    ref.update(updates)
    code = current.get("schoolCode", school_id)
    name = updates.get("name", current.get("name", code))

    if "isActive" in updates and updates["isActive"] != was_active:
        action = "SCHOOL_ACTIVATED" if updates["isActive"] else "SCHOOL_DEACTIVATED"
        verb = "Activated" if updates["isActive"] else "Deactivated (read-only)"
        summary = f"{verb} school {code} — {name}"
    else:
        action = "SCHOOL_UPDATED"
        summary = f"Updated school profile {code} — {name}"

    write_audit_log(
        db,
        "school",
        school_id,
        action,
        summary,
        user,
        school_id=school_id,
    )
    return {**(ref.get().to_dict() or {}), "id": school_id}


@app.post("/api/schools/{school_id}/seed")
def seed_school(school_id: str, user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    snap = db.collection("schools").document(school_id).get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="School not found.")
    data = snap.to_dict() or {}
    if not user_owns_school(user, data):
        raise HTTPException(status_code=403, detail="Only the school owner or platform admin can seed this school.")
    code = data.get("schoolCode", "SCH")
    if not bool(data.get("isActive", True)):
        raise HTTPException(
            status_code=403,
            detail=f"School {code} is currently inactive (read-only). Reactivate it before loading sample data.",
        )
    return seed_sample_data(user, school_id=school_id, school_code=code, force=False)


# ---------------------------------------------------------------------------
# Dashboard Analytics
# ---------------------------------------------------------------------------

@app.get("/api/dashboard")
def get_dashboard(
    request: Request,
    termId: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    school_id = resolve_school_id(request, user)
    depts = _school_docs_map("departments", school_id)
    terms = _school_docs_map("academic_terms", school_id)
    courses = _school_docs_map("courses", school_id)
    students = _school_docs_map("students", school_id)
    enrollments = _school_docs_map("enrollments", school_id)
    invoices = _school_docs_map("fee_invoices", school_id)
    payments = _school_docs_map("payments", school_id)

    filtered_enr = [e for e in enrollments.values() if not termId or e.get("termId") == termId]
    filtered_inv = [i for i in invoices.values() if not termId or i.get("termId") == termId]
    inv_ids = {i["id"] for i in filtered_inv}

    active_students = sum(1 for s in students.values() if s.get("status") == "ACTIVE")
    total_billed = 0.0
    total_collected = 0.0
    total_outstanding = 0.0
    overdue_count = 0
    overdue_amount = 0.0

    aging_buckets = {"Current": 0.0, "1-30 Days": 0.0, "31-60 Days": 0.0, "60+ Days": 0.0}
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
# Departments / Wings
# ---------------------------------------------------------------------------

@app.get("/api/departments")
def list_departments(request: Request, user: dict = Depends(get_current_user)):
    school_id = resolve_school_id(request, user)
    items = list(_school_docs_map("departments", school_id).values())
    items.sort(key=lambda x: x.get("code", ""))
    return items


@app.post("/api/departments", status_code=status.HTTP_201_CREATED)
def create_department(request: Request, body: DepartmentCreate, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    depts = _school_docs_map("departments", school_id)
    if any(d.get("code") == body.code for d in depts.values()):
        raise HTTPException(status_code=409, detail=f"Department code '{body.code}' already exists in this school.")
    ref = db.collection("departments").document()
    doc = {
        "schoolId": school_id,
        "code": body.code,
        "name": body.name.strip(),
        "headName": body.headName.strip(),
        "isActive": True,
        "createdAt": now_iso(),
    }
    ref.set(doc)
    write_audit_log(db, "department", ref.id, "CREATE", f"Created department {body.code} — {body.name}", user, school_id=school_id)
    return {**doc, "id": ref.id}


@app.patch("/api/departments/{dept_id}")
def update_department(request: Request, dept_id: str, body: DepartmentUpdate, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("departments").document(dept_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Department not found.")
    data = snap.to_dict() or {}
    if (data.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Department belongs to a different school.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if updates:
        ref.update(updates)
        write_audit_log(db, "department", dept_id, "UPDATE", f"Updated department {dept_id}", user, school_id=school_id)
    return {**(ref.get().to_dict() or {}), "id": dept_id}


# ---------------------------------------------------------------------------
# Academic Terms
# ---------------------------------------------------------------------------

@app.get("/api/terms")
def list_terms(request: Request, user: dict = Depends(get_current_user)):
    school_id = resolve_school_id(request, user)
    items = list(_school_docs_map("academic_terms", school_id).values())
    items.sort(key=lambda x: x.get("startDate", ""), reverse=True)
    return items


@app.post("/api/terms", status_code=status.HTTP_201_CREATED)
def create_term(request: Request, body: TermCreate, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    terms = _school_docs_map("academic_terms", school_id)
    if any(t.get("code") == body.code for t in terms.values()):
        raise HTTPException(status_code=409, detail=f"Term code '{body.code}' already exists in this school.")
    ref = db.collection("academic_terms").document()
    doc = {
        "schoolId": school_id,
        "code": body.code,
        "name": body.name.strip(),
        "startDate": body.startDate,
        "endDate": body.endDate,
        "feeDueDate": body.feeDueDate,
        "isActive": body.isActive,
        "createdAt": now_iso(),
    }
    ref.set(doc)
    write_audit_log(db, "academic_term", ref.id, "CREATE", f"Created term {body.code} ({body.name})", user, school_id=school_id)
    return {**doc, "id": ref.id}


@app.patch("/api/terms/{term_id}")
def update_term(request: Request, term_id: str, body: TermUpdate, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("academic_terms").document(term_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Academic term not found.")
    if ((snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Term belongs to a different school.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if updates:
        ref.update(updates)
        write_audit_log(db, "academic_term", term_id, "UPDATE", f"Updated term {term_id}", user, school_id=school_id)
    return {**(ref.get().to_dict() or {}), "id": term_id}


# ---------------------------------------------------------------------------
# Courses / Classes
# ---------------------------------------------------------------------------

@app.get("/api/courses")
def list_courses(request: Request, termId: Optional[str] = Query(default=None), user: dict = Depends(get_current_user)):
    school_id = resolve_school_id(request, user)
    depts = _school_docs_map("departments", school_id)
    courses = _school_docs_map("courses", school_id)
    enrollments = _school_docs_map("enrollments", school_id)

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
def create_course(request: Request, body: CourseCreate, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    dept_snap = db.collection("departments").document(body.departmentId).get()
    if not dept_snap.exists or ((dept_snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=400, detail="Referenced wing/department does not exist in this school.")
    existing_courses = _school_docs_map("courses", school_id)
    if any(c.get("courseCode") == body.courseCode for c in existing_courses.values()):
        raise HTTPException(status_code=409, detail=f"Class/course code '{body.courseCode}' already exists.")
    ref = db.collection("courses").document()
    doc = {
        "schoolId": school_id,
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
    write_audit_log(db, "course", ref.id, "CREATE", f"Added class {body.courseCode} — {body.title} (₹{body.tuitionFee:,.0f})", user, school_id=school_id)
    return {**doc, "id": ref.id}


@app.patch("/api/courses/{course_id}")
def update_course(request: Request, course_id: str, body: CourseUpdate, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("courses").document(course_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Class/course not found.")
    if ((snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Class belongs to a different school.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if "tuitionFee" in updates:
        updates["tuitionFee"] = round(float(updates["tuitionFee"]), 2)
    if updates:
        ref.update(updates)
        write_audit_log(db, "course", course_id, "UPDATE", f"Updated class {(snap.to_dict() or {}).get('courseCode', course_id)}", user, school_id=school_id)
    return {**(ref.get().to_dict() or {}), "id": course_id}


@app.delete("/api/courses/{course_id}")
def delete_course(request: Request, course_id: str, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("courses").document(course_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Class/course not found.")
    if ((snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Class belongs to a different school.")
    linked = list(db.collection("enrollments").where("courseId", "==", course_id).limit(1).stream())
    if linked:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete class with existing enrollments. Mark it inactive instead.",
        )
    code = (snap.to_dict() or {}).get("courseCode", course_id)
    ref.delete()
    write_audit_log(db, "course", course_id, "DELETE", f"Deleted class {code}", user, school_id=school_id)
    return {"deleted": True, "id": course_id}


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------

@app.get("/api/students")
def list_students(
    request: Request,
    search: Optional[str] = Query(default=None),
    statusFilter: Optional[str] = Query(default=None, alias="status"),
    departmentId: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    school_id = resolve_school_id(request, user)
    depts = _school_docs_map("departments", school_id)
    students = _school_docs_map("students", school_id)
    enrollments = _school_docs_map("enrollments", school_id)
    invoices = _school_docs_map("fee_invoices", school_id)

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
def student_statement(request: Request, student_id: str, user: dict = Depends(get_current_user)):
    school_id = resolve_school_id(request, user)
    db = get_db()
    stu_snap = db.collection("students").document(student_id).get()
    if not stu_snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    student = {**(stu_snap.to_dict() or {}), "id": stu_snap.id}
    if (student.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Student belongs to a different school.")

    depts = _school_docs_map("departments", school_id)
    courses = _school_docs_map("courses", school_id)
    terms = _school_docs_map("academic_terms", school_id)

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
def create_student(request: Request, body: StudentCreate, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    dept_snap = db.collection("departments").document(body.departmentId).get()
    if not dept_snap.exists or ((dept_snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=400, detail="Referenced wing/department does not exist in this school.")
    existing = _school_docs_map("students", school_id)
    if any(s.get("studentCode") == body.studentCode for s in existing.values()):
        raise HTTPException(status_code=409, detail=f"Student ID '{body.studentCode}' already exists in this school.")
    email_lower = body.email.lower()
    if any(s.get("email") == email_lower for s in existing.values()):
        raise HTTPException(status_code=409, detail=f"Email '{email_lower}' is already registered in this school.")
    ts = now_iso()
    ref = db.collection("students").document()
    doc = {
        "schoolId": school_id,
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
    write_audit_log(db, "student", ref.id, "CREATE", f"Registered student {body.studentCode} — {body.fullName}", user, school_id=school_id)
    return {**doc, "id": ref.id}


@app.patch("/api/students/{student_id}")
def update_student(request: Request, student_id: str, body: StudentUpdate, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("students").document(student_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    if ((snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Student belongs to a different school.")
    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if "departmentId" in updates:
        ds = db.collection("departments").document(updates["departmentId"]).get()
        if not ds.exists or ((ds.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
            raise HTTPException(status_code=400, detail="Referenced department does not exist in this school.")
    if updates:
        updates["updatedAt"] = now_iso()
        ref.update(updates)
        write_audit_log(db, "student", student_id, "UPDATE", f"Updated student {(snap.to_dict() or {}).get('studentCode', student_id)}", user, school_id=school_id)
    return {**(ref.get().to_dict() or {}), "id": student_id}


@app.delete("/api/students/{student_id}")
def delete_student(request: Request, student_id: str, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("students").document(student_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Student not found.")
    if ((snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Student belongs to a different school.")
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
    write_audit_log(db, "student", student_id, "DELETE", f"Deleted student record {code}", user, school_id=school_id)
    return {"deleted": True, "id": student_id}


# ---------------------------------------------------------------------------
# Enrollments
# ---------------------------------------------------------------------------

@app.get("/api/enrollments")
def list_enrollments(request: Request, termId: Optional[str] = Query(default=None), user: dict = Depends(get_current_user)):
    school_id = resolve_school_id(request, user)
    students = _school_docs_map("students", school_id)
    courses = _school_docs_map("courses", school_id)
    terms = _school_docs_map("academic_terms", school_id)
    enrollments = _school_docs_map("enrollments", school_id)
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
def enroll_student(request: Request, body: EnrollmentCreate, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    stu_snap = db.collection("students").document(body.studentId).get()
    crs_snap = db.collection("courses").document(body.courseId).get()
    trm_snap = db.collection("academic_terms").document(body.termId).get()
    if not stu_snap.exists or not crs_snap.exists or not trm_snap.exists:
        raise HTTPException(status_code=404, detail="Student, class, or term not found.")

    stu = stu_snap.to_dict() or {}
    crs = crs_snap.to_dict() or {}
    trm = trm_snap.to_dict() or {}
    if (
        (stu.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id
        or (crs.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id
        or (trm.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id
    ):
        raise HTTPException(status_code=403, detail="Enrollment records must belong to the active school.")

    if stu.get("status") != "ACTIVE":
        raise HTTPException(status_code=400, detail="Only ACTIVE students can be enrolled.")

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

    active_enr = (
        db.collection("enrollments")
        .where("courseId", "==", body.courseId)
        .where("termId", "==", body.termId)
        .stream()
    )
    current_count = sum(1 for d in active_enr if (d.to_dict() or {}).get("status") in ("ENROLLED", "COMPLETED"))
    if current_count >= int(crs.get("maxCapacity", 0)):
        raise HTTPException(status_code=409, detail=f"Class {crs.get('courseCode')} has reached max capacity ({crs.get('maxCapacity')}).")

    base_amt = round(float(crs.get("tuitionFee", 0)), 2)
    disc_amt = round(float(body.discountAmount), 2)
    if disc_amt > base_amt:
        raise HTTPException(status_code=400, detail="Discount cannot exceed tuition fee.")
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
        "schoolId": school_id,
        "studentId": body.studentId,
        "courseId": body.courseId,
        "termId": body.termId,
        "status": "ENROLLED",
        "enrolledAt": ts,
        "updatedAt": ts,
    }
    inv_doc = {
        "schoolId": school_id,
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
        school_id=school_id,
    )
    return {"enrollment": {**enr_doc, "id": enr_ref.id}, "invoice": {**inv_doc, "id": inv_ref.id}}


@app.patch("/api/enrollments/{enrollment_id}")
def update_enrollment(request: Request, enrollment_id: str, body: EnrollmentUpdate, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("enrollments").document(enrollment_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Enrollment not found.")
    if ((snap.to_dict() or {}).get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Enrollment belongs to a different school.")
    ts = now_iso()
    ref.update({"status": body.status, "updatedAt": ts})

    if body.status == "DROPPED":
        invs = list(db.collection("fee_invoices").where("enrollmentId", "==", enrollment_id).stream())
        for inv_snap in invs:
            inv = inv_snap.to_dict() or {}
            if float(inv.get("amountPaid", 0)) == 0.0 and inv.get("status") != "CANCELLED":
                inv_snap.reference.update({"status": "CANCELLED", "balanceDue": 0.0, "updatedAt": ts})
    write_audit_log(db, "enrollment", enrollment_id, "STATUS_CHANGE", f"Changed enrollment {enrollment_id} status to {body.status}.", user, school_id=school_id)
    return {**(ref.get().to_dict() or {}), "id": enrollment_id}


# ---------------------------------------------------------------------------
# Fee Invoices
# ---------------------------------------------------------------------------

@app.get("/api/invoices")
def list_invoices(
    request: Request,
    statusFilter: Optional[str] = Query(default=None, alias="status"),
    termId: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    school_id = resolve_school_id(request, user)
    students = _school_docs_map("students", school_id)
    courses = _school_docs_map("courses", school_id)
    terms = _school_docs_map("academic_terms", school_id)
    depts = _school_docs_map("departments", school_id)
    invoices = _school_docs_map("fee_invoices", school_id)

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
def update_invoice(request: Request, invoice_id: str, body: InvoiceUpdate, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    ref = db.collection("fee_invoices").document(invoice_id)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    inv = snap.to_dict() or {}
    if (inv.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
        raise HTTPException(status_code=403, detail="Invoice belongs to a different school.")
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
        school_id=school_id,
    )
    return {**inv, **updates, "id": invoice_id}


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

@app.get("/api/payments")
def list_payments(
    request: Request,
    method: Optional[str] = Query(default=None),
    statusFilter: Optional[str] = Query(default=None, alias="status"),
    user: dict = Depends(get_current_user),
):
    school_id = resolve_school_id(request, user)
    students = _school_docs_map("students", school_id)
    courses = _school_docs_map("courses", school_id)
    invoices = _school_docs_map("fee_invoices", school_id)
    terms = _school_docs_map("academic_terms", school_id)
    payments = _school_docs_map("payments", school_id)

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
def record_payment(request: Request, body: PaymentCreate, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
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
        if (inv.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
            raise HTTPException(status_code=403, detail="Invoice belongs to a different school.")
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
            "schoolId": school_id,
            "receiptNumber": receipt_no,
            "invoiceId": body.invoiceId,
            "studentId": inv.get("studentId", ""),
            "amount": amt,
            "paymentMethod": body.paymentMethod,
            "transactionRef": txn_ref_str,
            "paymentStatus": "SUCCESS",
            "notes": body.notes.strip() or "School fee payment",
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
            school_id=school_id,
            transaction=transaction,
        )
        return pay_doc, {**inv, "amountPaid": new_paid, "balanceDue": new_bal, "status": new_status, "id": body.invoiceId}

    pay_doc, updated_inv = _txn(db.transaction())
    return {"payment": {**pay_doc, "id": pay_ref.id}, "invoice": updated_inv}


@app.post("/api/payments/{payment_id}/refund")
def refund_payment(request: Request, payment_id: str, body: PaymentRefund, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    pay_ref = db.collection("payments").document(payment_id)

    @firestore.transactional
    def _txn(transaction):
        pay_snap = pay_ref.get(transaction=transaction)
        if not pay_snap.exists:
            raise HTTPException(status_code=404, detail="Payment not found.")
        pay = pay_snap.to_dict() or {}
        if (pay.get("schoolId") or DEFAULT_SCHOOL_ID) != school_id:
            raise HTTPException(status_code=403, detail="Payment belongs to a different school.")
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
            school_id=school_id,
            transaction=transaction,
        )
        return {**pay, "paymentStatus": "REFUNDED", "notes": body.notes.strip(), "id": payment_id}

    return _txn(db.transaction())


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@app.get("/api/reports/{report_type}")
def get_report(
    request: Request,
    report_type: str,
    termId: Optional[str] = Query(default=None),
    user: dict = Depends(get_current_user),
):
    school_id = resolve_school_id(request, user)
    depts = _school_docs_map("departments", school_id)
    terms = _school_docs_map("academic_terms", school_id)
    courses = _school_docs_map("courses", school_id)
    students = _school_docs_map("students", school_id)
    enrollments = _school_docs_map("enrollments", school_id)
    invoices = _school_docs_map("fee_invoices", school_id)
    payments = _school_docs_map("payments", school_id)

    if report_type == "outstanding":
        rows = []
        for inv in invoices.values():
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
        for p in payments.values():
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
# Audit Logs, Users & Role Management
# ---------------------------------------------------------------------------

@app.get("/api/audit-logs")
def list_audit_logs(request: Request, user: dict = Depends(require_role("admin", "owner", "accountant"))):
    school_id = resolve_school_id(request, user)
    logs = list(_school_docs_map("audit_logs", school_id).values())
    logs.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    return logs[:100]


@app.get("/api/users")
def list_users(user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    is_super = is_platform_admin(user)
    owner_uid = user.get("uid", "")
    users = []
    for snap in db.collection("users").stream():
        d = snap.to_dict() or {}
        d["id"] = snap.id
        if "schoolIds" not in d:
            d["schoolIds"] = ["*"] if d.get("role") == "admin" else [DEFAULT_SCHOOL_ID]
        if is_super or snap.id == owner_uid or d.get("ownerUid") == owner_uid:
            users.append(d)
    users.sort(key=lambda x: x.get("createdAt", ""))
    return users


@app.patch("/api/users/{uid}/role")
def update_user_role(uid: str, body: RoleUpdate, user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    is_super = is_platform_admin(user)
    target_ref = db.collection("users").document(uid)
    snap = target_ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="User not found.")
    target = snap.to_dict() or {}

    if not is_super:
        if target.get("ownerUid") != user.get("uid") or uid == user.get("uid"):
            raise HTTPException(status_code=403, detail="You can only manage employees invited to your schools.")
        if body.role in ("admin", "owner"):
            raise HTTPException(status_code=403, detail="Owners can only assign accountant or viewer roles.")
        if body.schoolIds:
            for sid in body.schoolIds:
                s_snap = db.collection("schools").document(sid).get()
                if not s_snap.exists or (s_snap.to_dict() or {}).get("ownerUid") != user.get("uid"):
                    raise HTTPException(status_code=403, detail="Cannot assign a school you do not own.")

    if target.get("role") == "admin" and body.role != "admin":
        admins = list(db.collection("users").where("role", "==", "admin").stream())
        if len(admins) <= 1:
            raise HTTPException(status_code=400, detail="Cannot demote the last remaining administrator.")
    assigned_schools = body.schoolIds
    if assigned_schools is None:
        assigned_schools = ["*"] if body.role == "admin" else (target.get("schoolIds") or [])
    if body.role == "admin":
        assigned_schools = ["*"]
    updates = {"role": body.role, "schoolIds": assigned_schools, "updatedAt": now_iso()}
    target_ref.update(updates)
    write_audit_log(
        db,
        "user",
        uid,
        "ROLE_CHANGE",
        f"Changed role for {target.get('email', uid)} to {body.role}.",
        user,
        school_id=(assigned_schools[0] if assigned_schools and assigned_schools[0] != "*" else DEFAULT_SCHOOL_ID),
    )
    return {**target, **updates, "id": uid}


@app.get("/api/invites")
def list_invites(user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    is_super = is_platform_admin(user)
    items = []
    for snap in db.collection("staff_invites").stream():
        d = snap.to_dict() or {}
        d["id"] = snap.id
        if is_super or d.get("ownerUid") == user.get("uid"):
            items.append(d)
    items.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    return items


@app.post("/api/invites", status_code=status.HTTP_201_CREATED)
def create_invite(body: StaffInviteCreate, user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    email_lower = body.email.strip().lower()
    if email_lower == user.get("email", "").lower():
        raise HTTPException(status_code=400, detail="You cannot invite yourself.")
    is_super = is_platform_admin(user)
    valid_schools = []
    for sid in body.schoolIds:
        s_snap = db.collection("schools").document(sid).get()
        if not s_snap.exists:
            raise HTTPException(status_code=404, detail=f"School '{sid}' not found.")
        if not is_super and (s_snap.to_dict() or {}).get("ownerUid") != user.get("uid"):
            raise HTTPException(status_code=403, detail="You can only invite staff to schools you own.")
        valid_schools.append(sid)

    ref = db.collection("staff_invites").document(email_lower)
    doc = {
        "email": email_lower,
        "role": body.role,
        "schoolIds": sorted(set(valid_schools)),
        "ownerUid": user.get("uid", ""),
        "invitedBy": user.get("email", ""),
        "status": "PENDING",
        "createdAt": now_iso(),
    }
    ref.set(doc)
    write_audit_log(
        db,
        "invite",
        email_lower,
        "STAFF_INVITED",
        f"Invited {email_lower} as {body.role} for {len(valid_schools)} school(s).",
        user,
        school_id=valid_schools[0],
    )
    return {**doc, "id": email_lower}


@app.delete("/api/invites/{email_key}")
def delete_invite(email_key: str, user: dict = Depends(require_role("admin", "owner"))):
    db = get_db()
    key = email_key.strip().lower()
    ref = db.collection("staff_invites").document(key)
    snap = ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Invite not found.")
    d = snap.to_dict() or {}
    if not is_platform_admin(user) and d.get("ownerUid") != user.get("uid"):
        raise HTTPException(status_code=403, detail="You can only revoke your own invites.")
    ref.delete()
    return {"deleted": True, "id": key}


@app.post("/api/admin/seed")
def trigger_seed(request: Request, user: dict = Depends(require_role("admin", "owner"))):
    school_id = resolve_school_id(request, user, require_active=True)
    db = get_db()
    snap = db.collection("schools").document(school_id).get()
    code = (snap.to_dict() or {}).get("schoolCode", "SCH-VPS-001") if snap.exists else "SCH-VPS-001"
    return seed_sample_data(user, school_id=school_id, school_code=code, force=False)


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
    return JSONResponse(status_code=200, content={"status": "EduPal API running. Frontend build missing."})
