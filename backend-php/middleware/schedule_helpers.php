<?php
declare(strict_types=1);

function get_app_timezone(): DateTimeZone
{
    $tzName = (string) (load_app_config()['attendance']['timezone'] ?? 'Asia/Ho_Chi_Minh');
    if ($tzName === '') {
        $tzName = 'Asia/Ho_Chi_Minh';
    }
    return new DateTimeZone($tzName);
}

/**
 * @return array{
 *   timezone: string,
 *   checkin_early_minutes: int,
 *   checkin_grace_after_end_minutes: int,
 *   teacher_mark_early_minutes: int,
 *   teacher_toggle_open_early_minutes: int
 * }
 */
function get_attendance_policy(): array
{
    $cfg = load_app_config()['attendance'] ?? [];
    return [
        'timezone' => (string) ($cfg['timezone'] ?? 'Asia/Ho_Chi_Minh'),
        'checkin_early_minutes' => max(0, (int) ($cfg['checkin_early_minutes'] ?? 15)),
        'checkin_grace_after_end_minutes' => max(0, (int) ($cfg['checkin_grace_after_end_minutes'] ?? 0)),
        'teacher_mark_early_minutes' => max(0, (int) ($cfg['teacher_mark_early_minutes'] ?? 30)),
        'teacher_toggle_open_early_minutes' => max(0, (int) ($cfg['teacher_toggle_open_early_minutes'] ?? 30)),
    ];
}

/**
 * @return array{startAt: string, endAt: string, normalizedSlot: string}|null
 */
function parse_time_slot_bounds(string $eventDate, string $timeSlot): ?array
{
    if (!is_valid_ymd_date($eventDate)) {
        return null;
    }

    if (preg_match('/^([01]\d|2[0-3]):([0-5]\d)\s*-\s*([01]\d|2[0-3]):([0-5]\d)$/', trim($timeSlot), $m) !== 1) {
        return null;
    }

    $startHm = $m[1] . ':' . $m[2];
    $endHm = $m[3] . ':' . $m[4];
    $startAt = "{$eventDate} {$startHm}:00";
    $endAt = "{$eventDate} {$endHm}:00";

    $tz = get_app_timezone();
    $startDt = DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', $startAt, $tz);
    $endDt = DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', $endAt, $tz);
    if (!$startDt || !$endDt || $endDt <= $startDt) {
        return null;
    }

    return [
        'startAt' => $startAt,
        'endAt' => $endAt,
        'normalizedSlot' => "{$startHm} - {$endHm}",
    ];
}

/**
 * @param array<string, mixed> $schedule
 * @return array{startAt: ?string, endAt: ?string}
 */
function resolve_schedule_bounds(array $schedule): array
{
    $rawStart = $schedule['start_at'] ?? $schedule['startAt'] ?? null;
    $rawEnd = $schedule['end_at'] ?? $schedule['endAt'] ?? null;

    if (is_string($rawStart) && $rawStart !== '' && is_string($rawEnd) && $rawEnd !== '') {
        return [
            'startAt' => $rawStart,
            'endAt' => $rawEnd,
        ];
    }

    $eventDate = (string) ($schedule['event_date'] ?? $schedule['eventDate'] ?? '');
    $timeSlot = (string) ($schedule['time_slot'] ?? $schedule['timeSlot'] ?? '');
    $parsed = parse_time_slot_bounds($eventDate, $timeSlot);
    if ($parsed !== null) {
        return [
            'startAt' => $parsed['startAt'],
            'endAt' => $parsed['endAt'],
        ];
    }

    return [
        'startAt' => null,
        'endAt' => null,
    ];
}

/**
 * @param array<string, mixed> $schedule
 * @return array{
 *   startAt: ?string,
 *   endAt: ?string,
 *   sessionStatus: string,
 *   isLocked: bool,
 *   effectiveCheckinOpen: bool,
 *   canTeacherMarkAttendance: bool,
 *   canTeacherOpenCheckin: bool,
 *   checkinClosedReason: ?string
 * }
 */
function evaluate_schedule_checkin_state(array $schedule, ?DateTimeImmutable $now = null): array
{
    $tz = get_app_timezone();
    $current = ($now ?? new DateTimeImmutable('now', $tz))->setTimezone($tz);
    $policy = get_attendance_policy();

    $sessionStatus = (string) ($schedule['session_status'] ?? $schedule['sessionStatus'] ?? 'scheduled');
    $isLocked = (bool) ($schedule['is_locked'] ?? $schedule['isLocked'] ?? false);
    $checkinFlag = (bool) ($schedule['checkin_open'] ?? $schedule['checkinOpen'] ?? false);

    $bounds = resolve_schedule_bounds($schedule);
    $startAt = $bounds['startAt'];
    $endAt = $bounds['endAt'];

    $startDt = $startAt !== null ? DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', $startAt, $tz) : false;
    $endDt = $endAt !== null ? DateTimeImmutable::createFromFormat('!Y-m-d H:i:s', $endAt, $tz) : false;
    $hasValidBounds = $startDt instanceof DateTimeImmutable && $endDt instanceof DateTimeImmutable && $endDt > $startDt;

    $isInactiveStatus = in_array($sessionStatus, ['cancelled', 'rescheduled'], true);
    $isCompleted = $sessionStatus === 'completed';

    $canTeacherMarkAttendance = false;
    $canTeacherOpenCheckin = false;
    $effectiveCheckinOpen = false;
    $closedReason = null;

    if ($hasValidBounds && !$isInactiveStatus && !$isLocked) {
        $teacherMarkFrom = $startDt->modify('-' . $policy['teacher_mark_early_minutes'] . ' minutes');
        $canTeacherMarkAttendance = $current >= $teacherMarkFrom;
    }

    if ($hasValidBounds && !$isInactiveStatus && !$isCompleted && !$isLocked) {
        $teacherOpenFrom = $startDt->modify('-' . $policy['teacher_toggle_open_early_minutes'] . ' minutes');
        $checkinUntil = $endDt->modify('+' . $policy['checkin_grace_after_end_minutes'] . ' minutes');
        $canTeacherOpenCheckin = $current >= $teacherOpenFrom && $current <= $checkinUntil;
    }

    if ($sessionStatus === 'cancelled') {
        $closedReason = 'SESSION_CANCELLED';
    } elseif ($sessionStatus === 'rescheduled') {
        $closedReason = 'SESSION_RESCHEDULED';
    } elseif ($isCompleted) {
        $closedReason = 'SESSION_COMPLETED';
    } elseif ($isLocked) {
        $closedReason = 'SESSION_LOCKED';
    } elseif (!$hasValidBounds) {
        $closedReason = 'SESSION_TIME_UNSET';
    } else {
        $checkinFrom = $startDt->modify('-' . $policy['checkin_early_minutes'] . ' minutes');
        $checkinUntil = $endDt->modify('+' . $policy['checkin_grace_after_end_minutes'] . ' minutes');

        if ($current < $checkinFrom) {
            $closedReason = 'CHECKIN_TOO_EARLY';
        } elseif ($current > $checkinUntil) {
            $closedReason = 'CHECKIN_EXPIRED';
        } elseif (!$checkinFlag) {
            $closedReason = 'CHECKIN_NOT_OPENED';
        } else {
            $effectiveCheckinOpen = true;
            $closedReason = null;
        }
    }

    return [
        'startAt' => $startAt,
        'endAt' => $endAt,
        'sessionStatus' => $sessionStatus,
        'isLocked' => $isLocked,
        'effectiveCheckinOpen' => $effectiveCheckinOpen,
        'canTeacherMarkAttendance' => $canTeacherMarkAttendance,
        'canTeacherOpenCheckin' => $canTeacherOpenCheckin,
        'checkinClosedReason' => $closedReason,
    ];
}

function format_checkin_closed_message(?string $reason): string
{
    return match ($reason) {
        'SESSION_CANCELLED' => 'Buổi học đã bị hủy, không thể điểm danh.',
        'SESSION_RESCHEDULED' => 'Buổi học đã được dời lịch, vui lòng điểm danh ở buổi mới.',
        'SESSION_COMPLETED' => 'Buổi học đã hoàn tất và đóng điểm danh.',
        'SESSION_LOCKED' => 'Buổi học đã bị khóa, không thể tự điểm danh.',
        'SESSION_TIME_UNSET' => 'Buổi học chưa có khung giờ hợp lệ để mở check-in.',
        'CHECKIN_TOO_EARLY' => 'Chưa đến khung giờ cho phép tự điểm danh của buổi học.',
        'CHECKIN_EXPIRED' => 'Buổi học đã kết thúc hoặc quá thời hạn tự điểm danh.',
        default => 'Buổi học này hiện chưa mở hoặc đã đóng cổng tự điểm danh.',
    };
}

/**
 * @param array<string, mixed> $row
 * @return array<string, mixed>
 */
function enrich_schedule_row(array $row, ?DateTimeImmutable $now = null): array
{
    $eval = evaluate_schedule_checkin_state($row, $now);
    return array_merge($row, [
        'startAt' => $eval['startAt'],
        'endAt' => $eval['endAt'],
        'sessionStatus' => $eval['sessionStatus'],
        'isLocked' => $eval['isLocked'],
        'effectiveCheckinOpen' => $eval['effectiveCheckinOpen'],
        'canTeacherMarkAttendance' => $eval['canTeacherMarkAttendance'],
        'canTeacherOpenCheckin' => $eval['canTeacherOpenCheckin'],
        'checkinClosedReason' => $eval['checkinClosedReason'],
    ]);
}
