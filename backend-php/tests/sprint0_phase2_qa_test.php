<?php
declare(strict_types=1);

/**
 * Sprint 0 Phien 2 Automated QA Suite (BUG-01, BUG-02, BUG-03, BUG-04, BUG-07)
 * Must ONLY run against an isolated *_qa or *_test database via run-qa-tests.ps1.
 */

date_default_timezone_set('Asia/Ho_Chi_Minh');

require_once __DIR__ . '/../config/database.php';
require_once __DIR__ . '/../middleware/cors.php';
require_once __DIR__ . '/../middleware/auth.php';
require_once __DIR__ . '/../middleware/schedule_helpers.php';
require_once __DIR__ . '/../middleware/audit.php';

$apiBase = getenv('IFBBPRO_TEST_API_BASE') ?: '';
$configuredDbName = (string) (load_app_config()['db']['name'] ?? '');
if (
    $configuredDbName === 'ifbbpro_center' ||
    (!str_ends_with($configuredDbName, '_qa') && !str_ends_with($configuredDbName, '_test'))
) {
    fwrite(
        STDERR,
        "REFUSED: sprint0_phase2_qa_test.php must ONLY run against an isolated *_qa or *_test database (got '{$configuredDbName}'). Use backend-php\\tests\\run-qa-tests.ps1.\n"
    );
    exit(1);
}
if ($apiBase === '' || str_contains($apiBase, '/ifbbpro-api')) {
    fwrite(
        STDERR,
        "REFUSED: IFBBPRO_TEST_API_BASE must point to an isolated QA PHP server (not Apache /ifbbpro-api). Use backend-php\\tests\\run-qa-tests.ps1.\n"
    );
    exit(1);
}

$passed = 0;
$failed = 0;

function p2_assert(bool $condition, string $label): void
{
    global $passed, $failed;
    if ($condition) {
        $passed++;
        echo "[PASS] {$label}\n";
    } else {
        $failed++;
        echo "[FAIL] {$label}\n";
    }
}

/**
 * @return array{status:int, body:array<string,mixed>, raw:string}
 */
function p2_http_json(string $method, string $path, ?array $payload = null, ?string $token = null): array
{
    global $apiBase;
    $headers = ['Content-Type: application/json', 'Accept: application/json'];
    if ($token !== null) {
        $headers[] = 'Authorization: Bearer ' . $token;
    }

    $opts = [
        'http' => [
            'method' => $method,
            'header' => implode("\r\n", $headers),
            'ignore_errors' => true,
            'timeout' => 10,
        ],
    ];
    if ($payload !== null) {
        $opts['http']['content'] = json_encode($payload, JSON_UNESCAPED_UNICODE);
    }

    $ctx = stream_context_create($opts);
    $raw = (string) @file_get_contents(rtrim($apiBase, '/') . $path, false, $ctx);
    $status = 0;
    if (isset($http_response_header) && is_array($http_response_header)) {
        foreach ($http_response_header as $line) {
            if (preg_match('#^HTTP/\S+\s+(\d{3})#', $line, $m) === 1) {
                $status = (int) $m[1];
            }
        }
    }
    $decoded = json_decode($raw, true);
    return [
        'status' => $status,
        'body' => is_array($decoded) ? $decoded : [],
        'raw' => $raw,
    ];
}

$pdo = get_pdo();
$runTag = 'p2qa_' . bin2hex(random_bytes(3));
$createdScheduleIds = [];
$createdUserIds = [];
$createdTeacherIds = [];
$createdStudentIds = [];

$cleanup = static function () use (
    $pdo,
    $runTag,
    &$createdScheduleIds,
    &$createdUserIds,
    &$createdTeacherIds,
    &$createdStudentIds
): void {
    if (!empty($createdScheduleIds)) {
        $inSch = implode(',', array_map('intval', $createdScheduleIds));
        $pdo->exec("DELETE FROM attendance WHERE schedule_id IN ({$inSch})");
        $pdo->exec("DELETE FROM schedules WHERE id IN ({$inSch})");
    }
    if (!empty($createdStudentIds)) {
        $inStu = implode(',', array_map('intval', $createdStudentIds));
        $pdo->exec("DELETE FROM attendance WHERE student_id IN ({$inStu})");
        $pdo->exec("DELETE FROM enrollments WHERE student_id IN ({$inStu})");
        $pdo->exec("DELETE FROM students WHERE id IN ({$inStu})");
    }
    if (!empty($createdTeacherIds)) {
        $inTea = implode(',', array_map('intval', $createdTeacherIds));
        $pdo->exec("DELETE FROM teachers WHERE id IN ({$inTea})");
    }
    if (!empty($createdUserIds)) {
        $inUsr = implode(',', array_map('intval', $createdUserIds));
        $pdo->exec("DELETE FROM users WHERE id IN ({$inUsr})");
    }
    $stmtAudit = $pdo->prepare("DELETE FROM audit_logs WHERE detail LIKE ?");
    $stmtAudit->execute(["%{$runTag}%"]);
};

try {
    // 1. Unit tests for schedule_helpers.php
    $validSlot = parse_time_slot_bounds('2026-12-18', '08:30 - 10:30');
    p2_assert(
        is_array($validSlot) &&
            $validSlot['startAt'] === '2026-12-18 08:30:00' &&
            $validSlot['endAt'] === '2026-12-18 10:30:00',
        'parse_time_slot_bounds() parses valid HH:MM - HH:MM slot'
    );
    p2_assert(
        parse_time_slot_bounds('2026-12-18', '21:00 - 19:00') === null,
        'parse_time_slot_bounds() rejects end time <= start time'
    );
    p2_assert(
        parse_time_slot_bounds('2026-12-18', 'Buoi toi') === null,
        'parse_time_slot_bounds() rejects non-time slot strings'
    );

    $tz = get_app_timezone();
    $refNow = new DateTimeImmutable('2026-12-18 10:00:00', $tz);
    $evalExpired = evaluate_schedule_checkin_state([
        'start_at' => '2026-12-18 07:00:00',
        'end_at' => '2026-12-18 09:00:00',
        'session_status' => 'scheduled',
        'is_locked' => 0,
        'checkin_open' => 1,
    ], $refNow);
    p2_assert(
        $evalExpired['effectiveCheckinOpen'] === false && $evalExpired['checkinClosedReason'] === 'CHECKIN_EXPIRED',
        'evaluate_schedule_checkin_state() closes check-in on expired session even when checkin_open=1'
    );

    $evalWindow = evaluate_schedule_checkin_state([
        'start_at' => '2026-12-18 09:30:00',
        'end_at' => '2026-12-18 11:30:00',
        'session_status' => 'scheduled',
        'is_locked' => 0,
        'checkin_open' => 1,
    ], $refNow);
    p2_assert(
        $evalWindow['effectiveCheckinOpen'] === true && $evalWindow['canTeacherMarkAttendance'] === true,
        'evaluate_schedule_checkin_state() allows active session inside Asia/Ho_Chi_Minh window'
    );

    // Hydrate tokens from existing QA fixture users
    $adminRow = $pdo->query("SELECT id, email, role, session_version FROM users WHERE role = 'admin' LIMIT 1")->fetch();
    $teacher1Row = $pdo->query(
        'SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers t ON t.user_id = u.id WHERE t.id = 1 LIMIT 1'
    )->fetch();
    $teacher2Row = $pdo->query(
        'SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN teachers t ON t.user_id = u.id WHERE t.id = 2 LIMIT 1'
    )->fetch();
    $student1Row = $pdo->query(
        'SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN students s ON s.user_id = u.id WHERE s.id = 1 LIMIT 1'
    )->fetch();
    $student2Row = $pdo->query(
        'SELECT u.id, u.email, u.role, u.session_version FROM users u JOIN students s ON s.user_id = u.id WHERE s.id = 2 LIMIT 1'
    )->fetch();

    p2_assert(
        is_array($adminRow) && is_array($teacher1Row) && is_array($teacher2Row) && is_array($student1Row) && is_array($student2Row),
        'QA fixtures for admin, teachers 1/2, and students 1/2 are present'
    );

    $adminToken = issue_access_token($adminRow);
    $teacher1Token = issue_access_token($teacher1Row);
    $teacher2Token = issue_access_token($teacher2Row);
    $student1Token = issue_access_token($student1Row);
    $student2Token = issue_access_token($student2Row);

    $now = new DateTimeImmutable('now', $tz);
    $today = $now->format('Y-m-d');
    $yesterday = $now->modify('-1 day')->format('Y-m-d');
    $tomorrow = $now->modify('+1 day')->format('Y-m-d');

    $insSch = $pdo->prepare(
        "INSERT INTO schedules
         (class_id, schedule_type, schedule_code, title, event_date, time_slot, start_at, end_at, location, registration_status, session_status, checkin_open, is_locked, summary)
         VALUES (?, 'class_session', ?, ?, ?, ?, ?, ?, 'P.204 - QA', 'open', ?, ?, ?, 'QA synthetic schedule')"
    );

    // Expired session (yesterday 18:30 - 20:30, checkin_open=1) -> BUG-03
    $codeExp = 'QA-EXP-' . substr($runTag, -4);
    $insSch->execute([1, $codeExp, "{$runTag} Expired Session", $yesterday, '18:30 - 20:30', "{$yesterday} 18:30:00", "{$yesterday} 20:30:00", 'scheduled', 1, 0]);
    $schExpiredId = (int) $pdo->lastInsertId();
    $createdScheduleIds[] = $schExpiredId;

    // Future session (tomorrow 18:30 - 20:30) -> BUG-02 / BUG-03
    $codeFut = 'QA-FUT-' . substr($runTag, -4);
    $insSch->execute([1, $codeFut, "{$runTag} Future Session", $tomorrow, '18:30 - 20:30', "{$tomorrow} 18:30:00", "{$tomorrow} 20:30:00", 'scheduled', 0, 0]);
    $schFutureId = (int) $pdo->lastInsertId();
    $createdScheduleIds[] = $schFutureId;

    // Active window helper timestamps (valid right now)
    $activeStart = $now->modify('-10 minutes')->format('Y-m-d H:i:s');
    $activeEnd1 = $now->modify('+60 minutes')->format('Y-m-d H:i:s');
    $activeEnd2 = $now->modify('+90 minutes')->format('Y-m-d H:i:s');

    // Cancelled session inside active window -> BUG-03
    $codeCan = 'QA-CAN-' . substr($runTag, -4);
    $insSch->execute([1, $codeCan, "{$runTag} Cancelled Session", $today, '08:00 - 10:00', $activeStart, $activeEnd1, 'cancelled', 1, 0]);
    $schCancelledId = (int) $pdo->lastInsertId();
    $createdScheduleIds[] = $schCancelledId;

    // Locked session inside active window -> BUG-03 + Admin override audit
    $codeLock = 'QA-LCK-' . substr($runTag, -4);
    $insSch->execute([1, $codeLock, "{$runTag} Locked Session", $today, '10:00 - 12:00', $activeStart, $activeEnd1, 'scheduled', 0, 1]);
    $schLockedId = (int) $pdo->lastInsertId();
    $createdScheduleIds[] = $schLockedId;

    // Two distinct sessions on the SAME DAY ($today) -> BUG-04
    $codeSame1 = 'QA-S1-' . substr($runTag, -4);
    $insSch->execute([1, $codeSame1, "{$runTag} Same Day Morning", $today, '08:30 - 10:30', $activeStart, $activeEnd1, 'scheduled', 1, 0]);
    $schSame1Id = (int) $pdo->lastInsertId();
    $createdScheduleIds[] = $schSame1Id;

    $codeSame2 = 'QA-S2-' . substr($runTag, -4);
    $insSch->execute([1, $codeSame2, "{$runTag} Same Day Afternoon", $today, '13:30 - 15:30', $activeStart, $activeEnd2, 'scheduled', 0, 0]);
    $schSame2Id = (int) $pdo->lastInsertId();
    $createdScheduleIds[] = $schSame2Id;

    // 2. BUG-03: Student cannot check into expired session even with checkin_open=1
    $resExpCheckin = p2_http_json('POST', '/student/attendance/check-in', ['scheduleId' => $schExpiredId], $student1Token);
    p2_assert(
        $resExpCheckin['status'] === 400 && ($resExpCheckin['body']['code'] ?? '') === 'CHECKIN_EXPIRED',
        'BUG-03: Student check-in on expired session rejected with 400 CHECKIN_EXPIRED even if checkin_open=1'
    );

    // Teacher can close expired checkin_open=1 -> 0, then cannot re-open -> 400 CHECKIN_OUTSIDE_WINDOW
    $resCloseExp = p2_http_json('PATCH', "/teacher/schedules/{$schExpiredId}/checkin-toggle", null, $teacher1Token);
    p2_assert(
        $resCloseExp['status'] === 200 && ($resCloseExp['body']['data']['checkinOpen'] ?? true) === false,
        'BUG-03: Teacher can close lingering checkin_open on expired session'
    );
    $resReopenExp = p2_http_json('PATCH', "/teacher/schedules/{$schExpiredId}/checkin-toggle", null, $teacher1Token);
    p2_assert(
        $resReopenExp['status'] === 400 && ($resReopenExp['body']['code'] ?? '') === 'CHECKIN_OUTSIDE_WINDOW',
        'BUG-03: Teacher cannot re-open check-in on expired session (400 CHECKIN_OUTSIDE_WINDOW)'
    );

    // 3. BUG-02 / BUG-03: Future & Cancelled sessions blocked
    $resFutStu = p2_http_json('POST', '/student/attendance/check-in', ['scheduleId' => $schFutureId], $student1Token);
    p2_assert(
        $resFutStu['status'] === 400 && ($resFutStu['body']['code'] ?? '') === 'CHECKIN_TOO_EARLY',
        'BUG-03: Student check-in on future session rejected with 400 CHECKIN_TOO_EARLY'
    );

    $resFutTea = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schFutureId,
        'sessionDate' => $tomorrow,
        'status' => 'present',
    ], $teacher1Token);
    p2_assert(
        $resFutTea['status'] === 400 && ($resFutTea['body']['code'] ?? '') === 'ATTENDANCE_TOO_EARLY',
        'BUG-02: Teacher marking future session blocked with 400 ATTENDANCE_TOO_EARLY'
    );

    $resFutToggle = p2_http_json('PATCH', "/teacher/schedules/{$schFutureId}/checkin-toggle", null, $teacher1Token);
    p2_assert(
        $resFutToggle['status'] === 400 && ($resFutToggle['body']['code'] ?? '') === 'CHECKIN_OUTSIDE_WINDOW',
        'BUG-02: Teacher cannot open check-in portal for future session'
    );

    $resCanStu = p2_http_json('POST', '/student/attendance/check-in', ['scheduleId' => $schCancelledId], $student1Token);
    p2_assert(
        $resCanStu['status'] === 400 && ($resCanStu['body']['code'] ?? '') === 'SESSION_NOT_ACTIVE',
        'BUG-03: Student check-in on cancelled session rejected with 400 SESSION_NOT_ACTIVE'
    );

    $resCanAdm = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schCancelledId,
        'sessionDate' => $today,
        'status' => 'present',
        'overrideReason' => $runTag,
    ], $adminToken);
    p2_assert(
        $resCanAdm['status'] === 400 && ($resCanAdm['body']['code'] ?? '') === 'SESSION_NOT_ACTIVE',
        'BUG-03: Cancelled session rejected even for Admin override'
    );

    // 4. BUG-01: Date mismatch and missing scheduleId rejected
    $resMismatch = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schSame2Id,
        'sessionDate' => '2099-01-01',
        'status' => 'present',
    ], $teacher1Token);
    p2_assert(
        $resMismatch['status'] === 400 && ($resMismatch['body']['code'] ?? '') === 'SESSION_DATE_MISMATCH',
        'BUG-01: Spoofed/mismatched sessionDate rejected with 400 SESSION_DATE_MISMATCH'
    );

    // 5. BUG-04: Two attendance records on the SAME DAY for the same student & class coexist without overwriting!
    $resSame1 = p2_http_json('POST', '/student/attendance/check-in', ['scheduleId' => $schSame1Id], $student1Token);
    p2_assert(
        $resSame1['status'] === 200 && ($resSame1['body']['data']['sessionDate'] ?? '') === $today,
        'BUG-03/04: Student self check-in succeeds on active same-day Morning session'
    );

    $resSame1Dup = p2_http_json('POST', '/student/attendance/check-in', ['scheduleId' => $schSame1Id], $student1Token);
    p2_assert(
        $resSame1Dup['status'] === 409 && ($resSame1Dup['body']['code'] ?? '') === 'ALREADY_MARKED',
        'BUG-03: Duplicate student check-in on same schedule blocked with 409 ALREADY_MARKED'
    );

    $resSame2 = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schSame2Id,
        'status' => 'late',
    ], $teacher1Token);
    p2_assert(
        $resSame2['status'] === 200 && ($resSame2['body']['data']['sessionDate'] ?? '') === $today,
        'BUG-04: Teacher marks student late on same-day Afternoon session omitting sessionDate (derived from DB)'
    );

    $checkTwo = $pdo->prepare(
        'SELECT schedule_id, status FROM attendance WHERE student_id = 1 AND schedule_id IN (?, ?) ORDER BY schedule_id ASC'
    );
    $checkTwo->execute([$schSame1Id, $schSame2Id]);
    $twoRows = $checkTwo->fetchAll();
    p2_assert(
        count($twoRows) === 2 &&
            (int) $twoRows[0]['schedule_id'] === $schSame1Id &&
            $twoRows[0]['status'] === 'present' &&
            (int) $twoRows[1]['schedule_id'] === $schSame2Id &&
            $twoRows[1]['status'] === 'late',
        'BUG-04: Student has 2 distinct attendance records on the same day without overwrite'
    );

    // Ownership checks (other teacher / other student)
    $resOtherTea = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schSame2Id,
        'status' => 'present',
    ], $teacher2Token);
    p2_assert($resOtherTea['status'] === 403, 'Ownership: Teacher 2 blocked from class 1 attendance (403)');

    $resOtherStu = p2_http_json('POST', '/student/attendance/check-in', ['scheduleId' => $schSame1Id], $student2Token);
    p2_assert($resOtherStu['status'] === 403, 'Ownership: Student 2 blocked from class 1 check-in (403)');

    $resUnenrolledStu = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 2,
        'scheduleId' => $schSame2Id,
        'status' => 'present',
    ], $teacher1Token);
    p2_assert($resUnenrolledStu['status'] === 403, 'Ownership: Marking non-enrolled student 2 in class 1 blocked (403)');

    // Admin override on locked session requires overrideReason and writes audit_logs
    $resLockTea = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schLockedId,
        'status' => 'present',
    ], $teacher1Token);
    p2_assert(
        $resLockTea['status'] === 403 && ($resLockTea['body']['code'] ?? '') === 'SESSION_LOCKED',
        'Locked session blocks teacher write (403 SESSION_LOCKED)'
    );

    $resLockAdmNoReason = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schLockedId,
        'status' => 'present',
    ], $adminToken);
    p2_assert(
        $resLockAdmNoReason['status'] === 400 && ($resLockAdmNoReason['body']['code'] ?? '') === 'OVERRIDE_REASON_REQUIRED',
        'Admin override on locked session requires overrideReason (400)'
    );

    $resLockAdmOk = p2_http_json('POST', '/teacher/classes/1/attendance', [
        'studentId' => 1,
        'scheduleId' => $schLockedId,
        'status' => 'present',
        'overrideReason' => "QA {$runTag} manual verify",
    ], $adminToken);
    p2_assert($resLockAdmOk['status'] === 200, 'Admin override succeeds with overrideReason (200)');

    $auditOverrideStmt = $pdo->prepare(
        "SELECT COUNT(*) FROM audit_logs WHERE action = 'ADMIN_ATTENDANCE_OVERRIDE' AND detail LIKE ?"
    );
    $auditOverrideStmt->execute(["%{$runTag}%"]);
    p2_assert(
        (int) $auditOverrideStmt->fetchColumn() === 1,
        'Admin override writes ADMIN_ATTENDANCE_OVERRIDE to audit_logs'
    );

    // 6. BUG-07: Transactional Role & Profile Sync + Session Invalidation
    $dummyHash = hash_user_password('QaTest#2026Valid!');
    $insU = $pdo->prepare(
        "INSERT INTO users (email, password_hash, full_name, role, is_active, account_status, session_version)
         VALUES (?, ?, ?, 'student', 1, 'active', 1)"
    );
    $uEmail1 = "{$runTag}_user1@ifbbpro.edu.vn";
    $insU->execute([$uEmail1, $dummyHash, "QA User 1 {$runTag}"]);
    $u1Id = (int) $pdo->lastInsertId();
    $createdUserIds[] = $u1Id;

    $uEmail2 = "{$runTag}_user2@ifbbpro.edu.vn";
    $insU->execute([$uEmail2, $dummyHash, "QA User 2 {$runTag}"]);
    $u2Id = (int) $pdo->lastInsertId();
    $createdUserIds[] = $u2Id;

    $insStu = $pdo->prepare(
        "INSERT INTO students (user_id, student_code, full_name, phone, email, status)
         VALUES (?, ?, ?, '0919999888', ?, 'active')"
    );
    $stuCodeTmp = 'HV-' . strtoupper(substr($runTag, -5));
    $insStu->execute([$u1Id, $stuCodeTmp, "QA Stu {$runTag}", $uEmail1]);
    $sTmpId = (int) $pdo->lastInsertId();
    $createdStudentIds[] = $sTmpId;

    $insEnr = $pdo->prepare("INSERT INTO enrollments (student_id, class_id, status) VALUES (?, 1, 'confirmed')");
    $insEnr->execute([$sTmpId]);
    $eTmpId = (int) $pdo->lastInsertId();

    $insTea = $pdo->prepare(
        "INSERT INTO teachers (user_id, teacher_code, full_name, phone, email, specialization, is_active)
         VALUES (NULL, ?, ?, '0909888777', ?, 'IELTS QA', 1)"
    );
    $teaCodeTmp = 'GV-' . strtoupper(substr($runTag, -5));
    $insTea->execute([$teaCodeTmp, "QA Tea {$runTag}", "{$runTag}_tea@ifbbpro.edu.vn"]);
    $tTmpId = (int) $pdo->lastInsertId();
    $createdTeacherIds[] = $tTmpId;

    $u1OldToken = issue_access_token([
        'id' => $u1Id,
        'email' => $uEmail1,
        'role' => 'student',
        'session_version' => 1,
    ]);

    $meBefore = p2_http_json('GET', '/auth/me', null, $u1OldToken);
    p2_assert($meBefore['status'] === 200, 'BUG-07: User token works before role change');

    // Attempt switch student -> teacher WITHOUT teacherProfileId
    $teaCountBefore = (int) $pdo->query('SELECT COUNT(*) FROM teachers')->fetchColumn();
    $roleNoProf = p2_http_json('PATCH', "/admin/users/{$u1Id}/role", ['role' => 'teacher'], $adminToken);
    $teaCountAfter = (int) $pdo->query('SELECT COUNT(*) FROM teachers')->fetchColumn();
    p2_assert(
        $roleNoProf['status'] === 409 &&
            ($roleNoProf['body']['code'] ?? '') === 'TEACHER_PROFILE_REQUIRED' &&
            $teaCountAfter === $teaCountBefore,
        'BUG-07: Switching to teacher without teacherProfileId returns 409 and never creates blank teacher profile'
    );

    // Switch student -> teacher WITH unlinked teacherProfileId
    $roleWithProf = p2_http_json('PATCH', "/admin/users/{$u1Id}/role", [
        'role' => 'teacher',
        'teacherProfileId' => $tTmpId,
    ], $adminToken);
    p2_assert(
        $roleWithProf['status'] === 200 &&
            (int) ($roleWithProf['body']['data']['linkedTeacherId'] ?? 0) === $tTmpId &&
            (int) ($roleWithProf['body']['data']['sessionVersion'] ?? 0) === 2,
        'BUG-07: Switching to teacher with unlinked profile links teacher.user_id and bumps session_version'
    );

    // Old JWT invalidated immediately
    $meAfter = p2_http_json('GET', '/auth/me', null, $u1OldToken);
    p2_assert(
        $meAfter['status'] === 401 && ($meAfter['body']['code'] ?? '') === 'SESSION_INVALIDATED',
        'BUG-07: Old JWT is rejected immediately with 401 SESSION_INVALIDATED after role change'
    );

    // Learning history preserved (students row + enrollment untouched)
    $enrStillThere = (int) $pdo->query("SELECT COUNT(*) FROM enrollments WHERE id = {$eTmpId}")->fetchColumn();
    p2_assert($enrStillThere === 1, 'BUG-07: Prior student profile and enrollment history remain intact after switching to teacher');

    // Linking an already-linked teacher profile to User 2 blocked (409 PROFILE_ALREADY_LINKED)
    $dupLink = p2_http_json('PATCH', "/admin/users/{$u2Id}/role", [
        'role' => 'teacher',
        'teacherProfileId' => $tTmpId,
    ], $adminToken);
    p2_assert(
        $dupLink['status'] === 409 && ($dupLink['body']['code'] ?? '') === 'PROFILE_ALREADY_LINKED',
        'BUG-07: Prevents linking already-assigned teacher profile to another user (409)'
    );

    // Admin self role modification blocked
    $adminSelf = p2_http_json('PATCH', '/admin/users/' . (int) $adminRow['id'] . '/role', ['role' => 'staff'], $adminToken);
    p2_assert(
        $adminSelf['status'] === 403 && ($adminSelf['body']['code'] ?? '') === 'SELF_ROLE_CHANGE_FORBIDDEN',
        'BUG-07: Admin blocked from modifying own role (403)'
    );
} finally {
    $cleanup();
}

echo "\nPhase 2 QA Summary: {$passed} passed, {$failed} failed.\n";
exit($failed > 0 ? 1 : 0);
