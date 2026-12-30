"""HS05: Read-only 360° learning, academic movement & tuition dossier aggregation."""
from __future__ import annotations

from typing import Any

from pymysql.connections import Connection

from app.core.attendance_metrics import compute_student_class_attendance_metrics
from app.core.tuition_helpers import (
    INVOICE_AGGREGATE_COLUMNS_SQL,
    classify_refund_payout_status,
    enrich_invoice_row,
)
from app.db import query_all, query_one, serialize_row, serialize_rows
from app.responses import ApiError


def _opt_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return None


def _norm_ts(val: Any, fallback_date: Any = None, default_time: str = "00:00:00") -> str:
    text = str(val or "").strip()
    if text:
        if len(text) == 10:
            return f"{text} {default_time}"
        return text[:19].replace("T", " ")
    fb = str(fallback_date or "").strip()
    if fb:
        return f"{fb[:10]} {default_time}"
    return "1970-01-01 00:00:00"


def _fmt_vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " đ"


def build_student_profile_360(
    conn: Connection,
    student_id: int,
    *,
    viewer_role: str,
    redact_internal: bool,
) -> dict[str, Any]:
    raw_student = query_one(
        conn,
        """SELECT s.id, s.user_id AS userId, s.student_code AS studentCode,
                  s.full_name AS fullName, s.phone, s.email,
                  u.email AS accountEmail,
                  s.date_of_birth AS dateOfBirth, s.id_card_number AS idCardNumber,
                  s.address, s.guardian_name AS guardianName,
                  s.guardian_phone AS guardianPhone, s.notes,
                  s.status, s.created_at AS createdAt
           FROM students s
           LEFT JOIN users u ON u.id = s.user_id
           WHERE s.id = %s
           LIMIT 1""",
        (student_id,),
    )
    if not raw_student:
        raise ApiError("NOT_FOUND", "Không tìm thấy hồ sơ học viên.", 404)

    student = serialize_row(raw_student) or {}
    student["id"] = int(student["id"])
    student["userId"] = int(student["userId"]) if student.get("userId") is not None else None
    student["hasAccount"] = student["userId"] is not None
    if redact_internal:
        student["notes"] = None

    # 1. Enrollments + Grades + Certificates + KQ03 Attendance Metrics
    raw_enrollments = serialize_rows(
        query_all(
            conn,
            """SELECT e.id AS enrollmentId, e.student_id AS studentId,
                      e.class_id AS classId, e.status AS enrollmentStatus,
                      e.quoted_fee AS quotedFee, e.enrolled_at AS enrolledAt,
                      c.class_code AS classCode, c.status AS classStatus,
                      c.campus, c.room, c.start_date AS startDate, c.end_date AS endDate,
                      co.id AS courseId, co.course_code AS courseCode, co.title AS courseTitle,
                      co.language_group AS languageGroup,
                      co.min_attendance_percent AS minAttendancePercent,
                      t.full_name AS teacherName,
                      g.id AS gradeId, g.midterm_score AS midtermScore,
                      g.final_score AS finalScore, g.overall_score AS overallScore,
                      g.result_label AS resultLabel, g.updated_at AS gradeUpdatedAt,
                      cert.id AS certId, cert.certificate_code AS certificateCode,
                      cert.grade_classification AS gradeClassification,
                      cert.overall_score AS certOverallScore,
                      cert.attendance_rate AS certAttendanceRate,
                      cert.status AS certStatus, cert.issued_at AS certIssuedAt,
                      cert.revoked_at AS certRevokedAt, cert.revoke_reason AS certRevokeReason,
                      cert.notes AS certNotes
               FROM enrollments e
               JOIN classes c ON c.id = e.class_id
               JOIN courses co ON co.id = c.course_id
               LEFT JOIN teachers t ON t.id = c.teacher_id
               LEFT JOIN grades g ON g.enrollment_id = e.id
               LEFT JOIN certificates cert ON cert.enrollment_id = e.id
               WHERE e.student_id = %s
               ORDER BY e.enrolled_at DESC, e.id DESC""",
            (student_id,),
        )
    )

    class_ids = sorted({int(r["classId"]) for r in raw_enrollments})
    sessions_by_class: dict[int, list[dict[str, Any]]] = {}
    if class_ids:
        placeholders = ",".join(["%s"] * len(class_ids))
        raw_sessions = serialize_rows(
            query_all(
                conn,
                f"""SELECT s.id, s.class_id AS classId, s.schedule_code AS scheduleCode,
                           s.title, s.event_date AS eventDate, s.time_slot AS timeSlot,
                           s.session_status AS sessionStatus,
                           COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) AS effectiveStartAt,
                           COALESCE(s.end_at, TIMESTAMP(s.event_date, '23:59:59')) AS effectiveEndAt,
                           (COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) <= NOW()) AS isOccurred
                    FROM schedules s
                    WHERE s.class_id IN ({placeholders}) AND s.schedule_type = 'class_session'
                    ORDER BY COALESCE(s.start_at, TIMESTAMP(s.event_date, '00:00:00')) ASC, s.id ASC""",
                class_ids,
            )
        )
        for sch in raw_sessions:
            sessions_by_class.setdefault(int(sch["classId"]), []).append(sch)

    att_rows_for_metrics = query_all(
        conn,
        "SELECT class_id, schedule_id, status FROM attendance WHERE student_id = %s",
        (student_id,),
    )
    att_by_class_schedule: dict[int, dict[int, str]] = {}
    for att_r in att_rows_for_metrics:
        att_by_class_schedule.setdefault(int(att_r["class_id"]), {})[
            int(att_r["schedule_id"])
        ] = str(att_r["status"])

    enrollments: list[dict[str, Any]] = []
    for row in raw_enrollments:
        cid = int(row["classId"])
        min_pct = int(row.get("minAttendancePercent") or 80)
        full_metrics = compute_student_class_attendance_metrics(
            enrollment={
                "enrollmentId": int(row["enrollmentId"]),
                "studentId": student_id,
                "studentCode": student["studentCode"],
                "fullName": student["fullName"],
                "phone": student["phone"],
                "email": student.get("email"),
                "enrolledAt": row.get("enrolledAt"),
            },
            sessions=sessions_by_class.get(cid, []),
            attendance_by_schedule=att_by_class_schedule.get(cid, {}),
            min_attendance_percent=min_pct,
        )
        attendance_summary = {
            "eligibleOccurredSessions": int(full_metrics["eligibleOccurredSessions"]),
            "markedSessions": int(full_metrics["markedSessions"]),
            "unmarkedSessions": int(full_metrics["unmarkedSessions"]),
            "upcomingSessions": int(full_metrics["upcomingSessions"]),
            "presentCount": int(full_metrics["presentCount"]),
            "lateCount": int(full_metrics["lateCount"]),
            "attendedCount": int(full_metrics["attendedCount"]),
            "absentExcusedCount": int(full_metrics["absentExcusedCount"]),
            "absentUnexcusedCount": int(full_metrics["absentUnexcusedCount"]),
            "totalAbsentCount": int(full_metrics["totalAbsentCount"]),
            "attendanceRate": full_metrics["attendanceRate"],
            "minAttendancePercent": int(full_metrics["minAttendancePercent"]),
            "meetsAttendanceRequirement": bool(full_metrics["meetsAttendanceRequirement"]),
            "warningLevel": str(full_metrics["warningLevel"]),
            "warningReasons": list(full_metrics["warningReasons"]),
        }

        grade_info: dict[str, Any] | None = None
        if row.get("gradeId") is not None:
            grade_info = {
                "midtermScore": _opt_float(row.get("midtermScore")),
                "finalScore": _opt_float(row.get("finalScore")),
                "overallScore": _opt_float(row.get("overallScore")),
                "resultLabel": row.get("resultLabel"),
                "updatedAt": row.get("gradeUpdatedAt"),
            }

        cert_info: dict[str, Any] | None = None
        if row.get("certId") is not None:
            cert_info = {
                "id": int(row["certId"]),
                "certificateCode": str(row["certificateCode"]),
                "gradeClassification": str(row["gradeClassification"]),
                "overallScore": _opt_float(row.get("certOverallScore")) or 0.0,
                "attendanceRate": _opt_float(row.get("certAttendanceRate")) or 0.0,
                "status": str(row["certStatus"]),
                "issuedAt": str(row["certIssuedAt"]),
                "revokedAt": row.get("certRevokedAt"),
                "revokeReason": row.get("certRevokeReason"),
                "notes": None if redact_internal else row.get("certNotes"),
            }

        enrollments.append(
            {
                "enrollmentId": int(row["enrollmentId"]),
                "classId": cid,
                "classCode": str(row["classCode"]),
                "classStatus": str(row["classStatus"]),
                "courseId": int(row["courseId"]),
                "courseCode": str(row["courseCode"]),
                "courseTitle": str(row["courseTitle"]),
                "languageGroup": str(row["languageGroup"]),
                "teacherName": row.get("teacherName"),
                "campus": row.get("campus"),
                "room": row.get("room"),
                "startDate": row.get("startDate"),
                "endDate": row.get("endDate"),
                "enrollmentStatus": str(row["enrollmentStatus"]),
                "quotedFee": int(row["quotedFee"]) if row.get("quotedFee") is not None else None,
                "enrolledAt": str(row["enrolledAt"]),
                "attendance": attendance_summary,
                "grade": grade_info,
                "certificate": cert_info,
            }
        )

    # 2. Academic Changes: TS05 Transfers, TS07 Reserves, TS01 Placement Tests, TS03 Waitlist
    raw_transfers = serialize_rows(
        query_all(
            conn,
            """SELECT ct.id, ct.from_enrollment_id AS fromEnrollmentId,
                      ct.to_enrollment_id AS toEnrollmentId,
                      ct.from_class_id AS fromClassId, fc.class_code AS fromClassCode,
                      ct.to_class_id AS toClassId, tc.class_code AS toClassCode,
                      ct.from_fee AS fromFee, ct.to_fee AS toFee, ct.fee_delta AS feeDelta,
                      ct.transferable_credit AS transferableCredit,
                      ct.credit_applied AS creditApplied,
                      ct.additional_due AS additionalDue, ct.excess_credit AS excessCredit,
                      ct.settlement_type AS settlementType, ct.reason,
                      u.full_name AS transferredByName, ct.created_at AS createdAt
               FROM class_transfers ct
               JOIN classes fc ON fc.id = ct.from_class_id
               JOIN classes tc ON tc.id = ct.to_class_id
               LEFT JOIN users u ON u.id = ct.transferred_by_user_id
               WHERE ct.student_id = %s
               ORDER BY ct.created_at DESC, ct.id DESC""",
            (student_id,),
        )
    )
    class_transfers = [
        {
            **tr,
            "id": int(tr["id"]),
            "fromEnrollmentId": int(tr["fromEnrollmentId"]),
            "toEnrollmentId": int(tr["toEnrollmentId"]),
            "fromClassId": int(tr["fromClassId"]),
            "toClassId": int(tr["toClassId"]),
            "fromFee": int(tr.get("fromFee") or 0),
            "toFee": int(tr.get("toFee") or 0),
            "feeDelta": int(tr.get("feeDelta") or 0),
            "transferableCredit": int(tr.get("transferableCredit") or 0),
            "creditApplied": int(tr.get("creditApplied") or 0),
            "additionalDue": int(tr.get("additionalDue") or 0),
            "excessCredit": int(tr.get("excessCredit") or 0),
        }
        for tr in raw_transfers
    ]

    raw_reserves = serialize_rows(
        query_all(
            conn,
            """SELECT er.id, er.source_enrollment_id AS sourceEnrollmentId,
                      er.source_class_id AS sourceClassId, sc.class_code AS sourceClassCode,
                      er.reserved_at AS reservedAt, er.expires_at AS expiresAt,
                      er.preserved_balance AS preservedBalance,
                      er.credit_consumed AS creditConsumed,
                      er.credit_applied_amount AS creditAppliedAmount,
                      er.additional_due AS additionalDue, er.excess_credit AS excessCredit,
                      er.status, er.returned_enrollment_id AS returnedEnrollmentId,
                      er.returned_class_id AS returnedClassId, rc.class_code AS returnedClassCode,
                      er.returned_at AS returnedAt, er.reason, er.return_note AS returnNote,
                      cu.full_name AS createdByName, ru.full_name AS returnedByName
               FROM enrollment_reserves er
               JOIN classes sc ON sc.id = er.source_class_id
               LEFT JOIN classes rc ON rc.id = er.returned_class_id
               LEFT JOIN users cu ON cu.id = er.created_by_user_id
               LEFT JOIN users ru ON ru.id = er.returned_by_user_id
               WHERE er.student_id = %s
               ORDER BY er.reserved_at DESC, er.id DESC""",
            (student_id,),
        )
    )
    enrollment_reserves = [
        {
            **rs,
            "id": int(rs["id"]),
            "sourceEnrollmentId": int(rs["sourceEnrollmentId"]),
            "sourceClassId": int(rs["sourceClassId"]),
            "preservedBalance": int(rs.get("preservedBalance") or 0),
            "creditConsumed": bool(rs.get("creditConsumed")),
            "creditAppliedAmount": int(rs.get("creditAppliedAmount") or 0),
            "additionalDue": int(rs.get("additionalDue") or 0),
            "excessCredit": int(rs.get("excessCredit") or 0),
            "returnedEnrollmentId": (
                int(rs["returnedEnrollmentId"])
                if rs.get("returnedEnrollmentId") is not None
                else None
            ),
            "returnedClassId": (
                int(rs["returnedClassId"])
                if rs.get("returnedClassId") is not None
                else None
            ),
        }
        for rs in raw_reserves
    ]

    raw_placement_tests = serialize_rows(
        query_all(
            conn,
            """SELECT pt.id, pt.language_group AS languageGroup, pt.test_date AS testDate,
                      pt.listening_score AS listeningScore, pt.reading_score AS readingScore,
                      pt.writing_score AS writingScore, pt.speaking_score AS speakingScore,
                      pt.overall_score AS overallScore, pt.recommended_level AS recommendedLevel,
                      pt.recommended_course_id AS recommendedCourseId,
                      co.course_code AS recommendedCourseCode,
                      co.title AS recommendedCourseTitle,
                      u.full_name AS evaluatedByName, pt.notes, pt.created_at AS createdAt
               FROM placement_tests pt
               LEFT JOIN courses co ON co.id = pt.recommended_course_id
               LEFT JOIN users u ON u.id = pt.evaluated_by_user_id
               WHERE pt.student_id = %s
               ORDER BY pt.test_date DESC, pt.id DESC""",
            (student_id,),
        )
    )
    placement_tests = [
        {
            **pt,
            "id": int(pt["id"]),
            "listeningScore": _opt_float(pt.get("listeningScore")),
            "readingScore": _opt_float(pt.get("readingScore")),
            "writingScore": _opt_float(pt.get("writingScore")),
            "speakingScore": _opt_float(pt.get("speakingScore")),
            "overallScore": _opt_float(pt.get("overallScore")) or 0.0,
            "recommendedCourseId": (
                int(pt["recommendedCourseId"])
                if pt.get("recommendedCourseId") is not None
                else None
            ),
            "notes": None if redact_internal else pt.get("notes"),
        }
        for pt in raw_placement_tests
    ]

    raw_waitlists = serialize_rows(
        query_all(
            conn,
            """SELECT wl.id, wl.course_id AS courseId, co.course_code AS courseCode,
                      co.title AS courseTitle, cp.name AS campusName,
                      wl.preferred_shift AS preferredShift, wl.preferred_days AS preferredDays,
                      wl.status, wl.priority_order AS priorityOrder,
                      wl.notified_at AS notifiedAt, nc.class_code AS notifiedClassCode,
                      ec.class_code AS enrolledClassCode, wl.notes, wl.created_at AS createdAt
               FROM waitlist_entries wl
               JOIN courses co ON co.id = wl.course_id
               LEFT JOIN campuses cp ON cp.id = wl.campus_id
               LEFT JOIN classes nc ON nc.id = wl.notified_class_id
               LEFT JOIN classes ec ON ec.id = wl.enrolled_class_id
               WHERE wl.student_id = %s
               ORDER BY wl.created_at DESC, wl.id DESC""",
            (student_id,),
        )
    )
    waitlist_entries = [
        {
            **wl,
            "id": int(wl["id"]),
            "courseId": int(wl["courseId"]),
            "priorityOrder": int(wl.get("priorityOrder") or 100),
            "notes": None if redact_internal else wl.get("notes"),
        }
        for wl in raw_waitlists
    ]

    # 3. Tuition Invoices, Ledger Payments & Refund Requests
    raw_invoices = serialize_rows(
        query_all(
            conn,
            f"""SELECT ti.id, ti.enrollment_id AS enrollmentId, ti.invoice_code AS invoiceCode,
                       c.class_code AS classCode, co.title AS courseTitle,
                       ti.amount_due AS amountDue, ti.amount_paid AS amountPaid,
                       {INVOICE_AGGREGATE_COLUMNS_SQL},
                       ti.payment_status AS paymentStatus, ti.due_date AS dueDate,
                       ti.paid_at AS paidAt
                FROM tuition_invoices ti
                JOIN enrollments e ON e.id = ti.enrollment_id
                JOIN classes c ON c.id = e.class_id
                JOIN courses co ON co.id = c.course_id
                WHERE e.student_id = %s
                ORDER BY ti.id DESC""",
            (student_id,),
        )
    )
    invoices: list[dict[str, Any]] = []
    for raw_inv in raw_invoices:
        enriched = enrich_invoice_row(raw_inv)
        eff_status = str(enriched["paymentStatus"])
        if (
            int(enriched.get("pendingPayoutAmount") or 0) > 0
            and int(enriched.get("disbursedRefundAmount") or 0) == 0
        ):
            eff_status = "pending_payout"
        invoices.append(
            {
                "id": int(enriched["id"]),
                "enrollmentId": int(enriched["enrollmentId"]),
                "invoiceCode": str(enriched["invoiceCode"]),
                "classCode": str(enriched["classCode"]),
                "courseTitle": str(enriched["courseTitle"]),
                "amountDue": int(enriched["amountDue"]),
                "amountPaid": int(enriched["amountPaid"]),
                "netPaid": int(enriched["netPaid"]),
                "amountRefunded": int(enriched["amountRefunded"]),
                "disbursedRefundAmount": int(enriched["disbursedRefundAmount"]),
                "pendingPayoutAmount": int(enriched["pendingPayoutAmount"]),
                "remainingBalance": int(enriched["remainingBalance"]),
                "refundableBalance": int(enriched["refundableBalance"]),
                "paymentStatus": str(enriched["paymentStatus"]),
                "effectivePaymentStatus": eff_status,
                "dueDate": str(enriched["dueDate"]),
                "paidAt": enriched.get("paidAt"),
            }
        )

    raw_payments = serialize_rows(
        query_all(
            conn,
            """SELECT tp.id, tp.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                      c.class_code AS classCode, tp.refund_request_id AS refundRequestId,
                      v.decided_at AS voidedAt, tp.entry_type AS entryType, tp.amount, tp.payment_method AS paymentMethod,
                      tp.disbursement_status AS disbursementStatus,
                      u.full_name AS actorName, tp.reference_code AS referenceCode,
                      tp.note, tp.transacted_at AS transactedAt
               FROM tuition_payments tp
               LEFT JOIN tuition_payment_voids v ON v.active_payment_id=tp.id AND v.status='approved'
               JOIN tuition_invoices ti ON ti.id = tp.invoice_id
               JOIN enrollments e ON e.id = ti.enrollment_id
               JOIN classes c ON c.id = e.class_id
               LEFT JOIN users u ON u.id = tp.actor_user_id
               WHERE e.student_id = %s
               ORDER BY tp.transacted_at DESC, tp.id DESC""",
            (student_id,),
        )
    )
    payments = [
        {
            **pm,
            "id": int(pm["id"]),
            "invoiceId": int(pm["invoiceId"]),
            "refundRequestId": (
                int(pm["refundRequestId"])
                if pm.get("refundRequestId") is not None
                else None
            ),
            "amount": int(pm.get("amount") or 0),
        }
        for pm in raw_payments
    ]

    raw_refunds = serialize_rows(
        query_all(
            conn,
            """SELECT rr.id, rr.invoice_id AS invoiceId, ti.invoice_code AS invoiceCode,
                      c.class_code AS classCode, rr.amount, rr.reason,
                      rr.refund_category AS refundCategory, rr.status,
                      tp.disbursement_status AS disbursementStatus,
                      req_u.full_name AS requestedByName,
                      app_u.full_name AS approvedByName,
                      rr.created_at AS createdAt, rr.decided_at AS decidedAt,
                      rr.disbursed_at AS disbursedAt
               FROM refund_requests rr
               JOIN tuition_invoices ti ON ti.id = rr.invoice_id
               JOIN enrollments e ON e.id = ti.enrollment_id
               JOIN classes c ON c.id = e.class_id
               LEFT JOIN tuition_payments tp
                 ON tp.refund_request_id = rr.id AND tp.entry_type = 'refund'
               LEFT JOIN users req_u ON req_u.id = rr.requested_by_user_id
               LEFT JOIN users app_u ON app_u.id = rr.approved_by_user_id
               WHERE e.student_id = %s
               ORDER BY rr.created_at DESC, rr.id DESC""",
            (student_id,),
        )
    )
    refund_requests = [
        {
            "id": int(rf["id"]),
            "invoiceId": int(rf["invoiceId"]),
            "invoiceCode": str(rf["invoiceCode"]),
            "classCode": str(rf["classCode"]),
            "amount": int(rf.get("amount") or 0),
            "reason": str(rf["reason"]),
            "refundCategory": str(rf["refundCategory"]),
            "status": str(rf["status"]),
            "payoutStatus": classify_refund_payout_status(
                str(rf.get("status") or ""),
                rf.get("disbursementStatus"),
            ),
            "requestedByName": rf.get("requestedByName"),
            "approvedByName": rf.get("approvedByName"),
            "createdAt": str(rf["createdAt"]),
            "decidedAt": rf.get("decidedAt"),
            "disbursedAt": rf.get("disbursedAt"),
        }
        for rf in raw_refunds
    ]

    # 4. Recent Attendance Log (latest 50 entries)
    raw_recent_att = serialize_rows(
        query_all(
            conn,
            """SELECT a.id, a.class_id AS classId, c.class_code AS classCode,
                      a.schedule_id AS scheduleId, s.schedule_code AS scheduleCode,
                      s.title AS scheduleTitle, s.time_slot AS timeSlot,
                      a.session_date AS sessionDate, a.status,
                      a.marked_by_role AS markedByRole, a.checked_in_at AS checkedInAt,
                      a.note
               FROM attendance a
               JOIN classes c ON c.id = a.class_id
               LEFT JOIN schedules s ON s.id = a.schedule_id
               WHERE a.student_id = %s
               ORDER BY a.session_date DESC, a.checked_in_at DESC, a.id DESC
               LIMIT 50""",
            (student_id,),
        )
    )
    recent_attendance = [
        {
            **att,
            "id": int(att["id"]),
            "classId": int(att["classId"]),
            "scheduleId": int(att["scheduleId"]),
        }
        for att in raw_recent_att
    ]

    # 5. Unified 360° Timeline
    timeline: list[dict[str, Any]] = []
    for pt in placement_tests:
        rec_label = (
            f" · Khuyến nghị {pt['recommendedCourseCode']}"
            if pt.get("recommendedCourseCode")
            else ""
        )
        timeline.append(
            {
                "id": f"pt-{pt['id']}",
                "category": "placement_test",
                "occurredAt": _norm_ts(pt.get("testDate"), pt.get("createdAt"), "09:00:00"),
                "title": f"Thi xếp lớp {pt['languageGroup']} ({pt['overallScore']:.2f})",
                "detail": f"Trình độ đề xuất: {pt['recommendedLevel']}{rec_label}",
                "badgeLabel": "TS01",
                "tone": "info",
            }
        )

    for wl in waitlist_entries:
        timeline.append(
            {
                "id": f"wl-{wl['id']}",
                "category": "waitlist",
                "occurredAt": _norm_ts(wl.get("createdAt")),
                "title": f"Đăng ký danh sách chờ khóa {wl['courseCode']}",
                "detail": f"Ca {wl['preferredShift']} · Trạng thái: {wl['status']}",
                "badgeLabel": "TS03",
                "tone": "neutral",
            }
        )

    for enr in enrollments:
        timeline.append(
            {
                "id": f"enr-{enr['enrollmentId']}",
                "category": "enrollment",
                "occurredAt": _norm_ts(enr.get("enrolledAt")),
                "title": f"Ghi danh lớp {enr['classCode']} ({enr['courseTitle']})",
                "detail": f"Trạng thái hiện tại: {enr['enrollmentStatus']}",
                "badgeLabel": "Ghi danh",
                "tone": "success" if enr["enrollmentStatus"] == "confirmed" else "neutral",
            }
        )
        cert = enr.get("certificate")
        if cert:
            timeline.append(
                {
                    "id": f"cert-{cert['id']}",
                    "category": "certificate",
                    "occurredAt": _norm_ts(cert.get("issuedAt")),
                    "title": f"Cấp chứng chỉ {cert['certificateCode']} ({cert['gradeClassification']})",
                    "detail": f"Lớp {enr['classCode']} · Điểm tổng kết {cert['overallScore']:.2f}",
                    "badgeLabel": "CC01",
                    "tone": "success" if cert["status"] == "issued" else "danger",
                }
            )

    for tr in class_transfers:
        timeline.append(
            {
                "id": f"tr-{tr['id']}",
                "category": "transfer",
                "occurredAt": _norm_ts(tr.get("createdAt")),
                "title": f"Chuyển lớp {tr['fromClassCode']} → {tr['toClassCode']}",
                "detail": f"Cấn trừ {_fmt_vnd(tr['creditApplied'])} · Lý do: {tr['reason']}",
                "badgeLabel": "TS05",
                "tone": "info",
            }
        )

    for rs in enrollment_reserves:
        timeline.append(
            {
                "id": f"res-{rs['id']}",
                "category": "reserve",
                "occurredAt": _norm_ts(rs.get("reservedAt")),
                "title": f"Bảo lưu lớp {rs['sourceClassCode']} ({_fmt_vnd(rs['preservedBalance'])})",
                "detail": f"Hạn bảo lưu: {rs['expiresAt']} · Lý do: {rs['reason']}",
                "badgeLabel": "TS07",
                "tone": "warning",
            }
        )
        if rs.get("returnedAt"):
            timeline.append(
                {
                    "id": f"res-ret-{rs['id']}",
                    "category": "reserve_return",
                    "occurredAt": _norm_ts(rs.get("returnedAt")),
                    "title": f"Quay lại học lớp {rs.get('returnedClassCode') or ''}".strip(),
                    "detail": f"Áp dụng số dư bảo lưu {_fmt_vnd(rs['creditAppliedAmount'])}",
                    "badgeLabel": "TS07",
                    "tone": "success",
                }
            )

    ledgered_refund_ids: set[int] = set()
    for pm in payments:
        is_pay = pm["entryType"] == "payment"
        if pm.get("voidedAt"):
            timeline.append({
                "id": f"void-{pm['id']}",
                "category": "payment",
                "occurredAt": _norm_ts(pm["voidedAt"]),
                "title": f"Hủy phiếu thu {_fmt_vnd(pm['amount'])}",
                "detail": f"Hóa đơn {pm['invoiceCode']} · Lớp {pm['classCode']}",
                "badgeLabel": "Đã hủy",
                "tone": "danger",
            })
        if not is_pay and pm.get("refundRequestId") is not None:
            ledgered_refund_ids.add(int(pm["refundRequestId"]))
        ref_text = f" ({pm['referenceCode']})" if pm.get("referenceCode") else ""
        timeline.append(
            {
                "id": f"pm-{pm['id']}",
                "category": "payment" if is_pay else "refund",
                "occurredAt": _norm_ts(pm.get("transactedAt")),
                "title": (
                    f"Thu học phí {_fmt_vnd(pm['amount'])}{ref_text}"
                    if is_pay
                    else f"Hoàn học phí {_fmt_vnd(pm['amount'])}{ref_text}"
                ),
                "detail": f"Hóa đơn {pm['invoiceCode']} · Lớp {pm['classCode']}",
                "badgeLabel": "Phiếu đã hủy" if pm.get("voidedAt") else ("Thu phí" if is_pay else "Hoàn phí"),
                "tone": "success" if is_pay else "warning",
            }
        )

    for rf in refund_requests:
        if rf["id"] in ledgered_refund_ids:
            continue
        timeline.append(
            {
                "id": f"rf-{rf['id']}",
                "category": "refund",
                "occurredAt": _norm_ts(rf.get("decidedAt") or rf.get("createdAt")),
                "title": f"Yêu cầu hoàn phí {_fmt_vnd(rf['amount'])} ({rf['status']})",
                "detail": f"Hóa đơn {rf['invoiceCode']} · Lý do: {rf['reason']}",
                "badgeLabel": "Hoàn phí",
                "tone": "warning" if rf["status"] == "pending" else "neutral",
            }
        )

    att_status_labels = {
        "present": ("Có mặt", "success"),
        "late": ("Đi trễ", "warning"),
        "absent_excused": ("Vắng có phép", "info"),
        "absent_unexcused": ("Vắng không phép", "danger"),
    }
    for att in recent_attendance[:15]:
        st_label, st_tone = att_status_labels.get(
            str(att.get("status") or ""), ("Điểm danh", "neutral")
        )
        sch_label = att.get("scheduleCode") or att.get("scheduleTitle") or f"#{att['scheduleId']}"
        timeline.append(
            {
                "id": f"att-{att['id']}",
                "category": "attendance",
                "occurredAt": _norm_ts(att.get("checkedInAt"), att.get("sessionDate")),
                "title": f"Điểm danh: {st_label} ({att['classCode']})",
                "detail": f"Buổi {sch_label} · Ngày {att['sessionDate']}",
                "badgeLabel": st_label,
                "tone": st_tone,
            }
        )

    timeline.sort(key=lambda ev: (str(ev["occurredAt"]), str(ev["id"])), reverse=True)

    # 6. KPIs Summary
    total_attended = sum(int(e["attendance"]["attendedCount"]) for e in enrollments)
    total_marked = sum(int(e["attendance"]["markedSessions"]) for e in enrollments)
    overall_att_rate = (
        round((total_attended * 100.0) / total_marked, 2) if total_marked > 0 else None
    )

    scored_grades = [
        float(e["grade"]["overallScore"])
        for e in enrollments
        if e["grade"] is not None and e["grade"].get("overallScore") is not None
    ]
    avg_overall_score = (
        round(sum(scored_grades) / len(scored_grades), 2) if scored_grades else None
    )

    kpis = {
        "totalEnrollments": len(enrollments),
        "activeEnrollmentsCount": sum(
            1
            for e in enrollments
            if e["enrollmentStatus"] in {"pending", "confirmed"}
        ),
        "completedClassesCount": sum(
            1
            for e in enrollments
            if e["enrollmentStatus"] == "confirmed"
            and (
                e["classStatus"] == "completed"
                or (
                    e["certificate"] is not None
                    and e["certificate"].get("status") == "issued"
                )
            )
        ),
        "transferredEnrollmentsCount": sum(
            1 for e in enrollments if e["enrollmentStatus"] == "transferred"
        ),
        "reservedEnrollmentsCount": sum(
            1 for e in enrollments if e["enrollmentStatus"] == "reserved"
        ),
        "cancelledEnrollmentsCount": sum(
            1 for e in enrollments if e["enrollmentStatus"] == "cancelled"
        ),
        "overallAttendanceRate": overall_att_rate,
        "totalAttendedSessions": total_attended,
        "totalMarkedSessions": total_marked,
        "attendanceWarningCount": sum(
            1
            for e in enrollments
            if e["enrollmentStatus"] == "confirmed"
            and e["attendance"]["warningLevel"] in {"warning", "critical"}
        ),
        "averageOverallScore": avg_overall_score,
        "issuedCertificatesCount": sum(
            1
            for e in enrollments
            if e["certificate"] is not None
            and e["certificate"].get("status") == "issued"
        ),
        "totalAmountDue": sum(int(inv["amountDue"]) for inv in invoices),
        "totalAmountPaid": sum(int(inv["amountPaid"]) for inv in invoices),
        "totalNetPaid": sum(int(inv["netPaid"]) for inv in invoices),
        "totalDisbursedRefund": sum(int(inv["disbursedRefundAmount"]) for inv in invoices),
        "totalDebt": sum(int(inv["remainingBalance"]) for inv in invoices),
        "activeReserveBalance": sum(
            int(rs["preservedBalance"])
            for rs in enrollment_reserves
            if rs["status"] == "active" and not rs["creditConsumed"]
        ),
    }

    return {
        "viewerRole": viewer_role,
        "internalNotesRedacted": redact_internal,
        "student": student,
        "kpis": kpis,
        "enrollments": enrollments,
        "academicChanges": {
            "classTransfers": class_transfers,
            "enrollmentReserves": enrollment_reserves,
            "placementTests": placement_tests,
            "waitlistEntries": waitlist_entries,
        },
        "tuition": {
            "invoices": invoices,
            "payments": payments,
            "refundRequests": refund_requests,
        },
        "recentAttendance": recent_attendance,
        "timeline": timeline,
    }
