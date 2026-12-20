import { useState } from 'react';
import { useCatalog } from '../hooks/useCatalog';
import { fetchRules, updateRule } from '../services/rules';
import type { CampusRule, CourseRule, TeacherRule } from '../types/rules';
import { CatalogDialog } from './CatalogDialog';
import { PeriodList } from './TeachingAvailability';
import './catalog.css';

type Edit =
  | { kind: 'teacher'; item: TeacherRule }
  | { kind: 'course'; item: CourseRule }
  | { kind: 'campus'; item: CampusRule };

const titles = {
  teacher: 'Chuyên môn và giới hạn dạy',
  course: 'Thiết bị bắt buộc',
  campus: 'Thời gian di chuyển',
};

function minutesText(value: number | null) {
  return value === null ? 'Chưa đặt' : `${value} phút`;
}

export function ScheduleRulesPanel({ canEdit = false }: { canEdit?: boolean }) {
  const { data, error, reload } = useCatalog(fetchRules);
  const [teacherId, setTeacherId] = useState<number>();
  const [courseId, setCourseId] = useState<number>();
  const [campusId, setCampusId] = useState<number>();
  const [edit, setEdit] = useState<Edit>();
  const [notice, setNotice] = useState('');

  if (error)
    return (
      <div className="rbac-card" role="alert">
        {error}{' '}
        <button className="rbac-btn rbac-btn--outline" onClick={reload}>
          Thử lại
        </button>
      </div>
    );
  if (!data)
    return (
      <p className="rbac-card" role="status">
        Đang tải điều kiện xếp lịch…
      </p>
    );

  const { teachers, courses, campuses } = data;
  const teacher = teachers.find((t) => t.id === teacherId) ?? teachers[0];
  const course = courses.find((c) => c.id === courseId) ?? courses[0];
  const campus = campuses.find((c) => c.id === campusId) ?? campuses[0];

  async function save(form: FormData) {
    if (!edit) return;
    if (edit.kind === 'teacher') {
      await updateRule(edit.item.id, {
        resource: 'teachers',
        body: {
          courseIds: form.getAll('course').map(Number),
          maxDailyMinutes: form.get('daily') ? Number(form.get('daily')) : null,
          maxWeeklyMinutes: form.get('weekly') ? Number(form.get('weekly')) : null,
        },
      });
    } else if (edit.kind === 'course') {
      await updateRule(edit.item.id, {
        resource: 'courses',
        body: { requiredEquipment: String(form.get('equipment')).trim() },
      });
    } else {
      await updateRule(edit.item.id, {
        resource: 'campuses',
        body: { travelMinutes: Number(form.get('travel')) },
      });
    }
    setEdit(undefined);
    setNotice('Đã lưu điều kiện cho các buổi xếp mới.');
    reload();
  }

  return (
    <section className="rbac-card sc-catalog sc-rules">
      <h2>Điều kiện xếp lịch</h2>
      {notice && (
        <p role="status" className="rbac-alert rbac-alert--success">
          {notice}
        </p>
      )}
      {teacher ? (
        <>
          <div className="sc-toolbar">
            <div className="rbac-field">
              <label htmlFor="rule-teacher">Giáo viên</label>
              <select
                id="rule-teacher"
                value={teacher.id}
                onChange={(e) => setTeacherId(Number(e.target.value))}
              >
                {teachers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.teacherCode} · {t.fullName}
                  </option>
                ))}
              </select>
            </div>
            {canEdit && (
              <button
                className="rbac-btn rbac-btn--outline"
                onClick={() => setEdit({ kind: 'teacher', item: teacher })}
              >
                Sửa điều kiện dạy
              </button>
            )}
          </div>
          <div className="sc-rule-summary">
            <div>
              <b>Chuyên môn</b>
              {teacher.specialization}
            </div>
            <div>
              <b>Tối đa mỗi ngày</b>
              {minutesText(teacher.maxDailyMinutes)}
            </div>
            <div>
              <b>Tối đa mỗi tuần</b>
              {minutesText(teacher.maxWeeklyMinutes)}
            </div>
          </div>
          <p className="rbac-muted">
            <strong>Khóa được dạy · </strong>
            {teacher.courseIds.length
              ? courses
                  .filter((c) => teacher.courseIds.includes(c.id))
                  .map((c) => c.courseCode)
                  .join(', ')
              : 'Theo phân công của lớp'}
          </p>
          <strong>Giờ rảnh và bận hằng tuần</strong>
          <PeriodList periods={teacher.availability} />
        </>
      ) : (
        <p className="rbac-muted">Chưa có giáo viên.</p>
      )}
      {course && (
        <>
          <div className="sc-toolbar sc-divider">
            <div className="rbac-field">
              <label htmlFor="rule-course">Khóa học</label>
              <select
                id="rule-course"
                value={course.id}
                onChange={(e) => setCourseId(Number(e.target.value))}
              >
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.courseCode} · {c.title}
                  </option>
                ))}
              </select>
            </div>
            {canEdit && (
              <button
                className="rbac-btn rbac-btn--outline"
                onClick={() => setEdit({ kind: 'course', item: course })}
              >
                Sửa yêu cầu thiết bị
              </button>
            )}
          </div>
          <p className="rbac-muted">
            <strong>Thiết bị bắt buộc · </strong>
            {course.requiredEquipment || 'Chưa yêu cầu'}
          </p>
        </>
      )}
      {campus ? (
        <>
          <div className="sc-toolbar sc-divider">
            <div className="rbac-field">
              <label htmlFor="rule-campus">Cơ sở</label>
              <select
                id="rule-campus"
                value={campus.id}
                onChange={(e) => setCampusId(Number(e.target.value))}
              >
                {campuses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.campusCode} · {c.name}
                  </option>
                ))}
              </select>
            </div>
            {canEdit && (
              <button
                className="rbac-btn rbac-btn--outline"
                onClick={() => setEdit({ kind: 'campus', item: campus })}
              >
                Sửa thời gian di chuyển
              </button>
            )}
          </div>
          <p className="rbac-muted">
            <strong>Di chuyển · {campus.travelMinutes} phút.</strong> Khi chuyển cơ sở, áp dụng số
            phút lớn hơn giữa nơi đi và nơi đến.
          </p>
        </>
      ) : (
        <p className="rbac-muted">Thêm cơ sở để khai báo thời gian di chuyển.</p>
      )}
      {edit && (
        <CatalogDialog title={titles[edit.kind]} onCancel={() => setEdit(undefined)} onSave={save}>
          {edit.kind === 'teacher' ? (
            <>
              <strong>{edit.item.fullName}</strong>
              <div className="rbac-field-row">
                <div className="rbac-field">
                  <label htmlFor="max-daily">Phút tối đa / ngày</label>
                  <input
                    id="max-daily"
                    name="daily"
                    type="number"
                    min={1}
                    max={1440}
                    defaultValue={edit.item.maxDailyMinutes ?? ''}
                  />
                </div>
                <div className="rbac-field">
                  <label htmlFor="max-weekly">Phút tối đa / tuần</label>
                  <input
                    id="max-weekly"
                    name="weekly"
                    type="number"
                    min={1}
                    max={10080}
                    defaultValue={edit.item.maxWeeklyMinutes ?? ''}
                  />
                </div>
              </div>
              <p className="rbac-muted">
                Để trống nếu không giới hạn. Tuần tính từ thứ Hai đến Chủ nhật.
              </p>
              <strong>Khóa được dạy</strong>
              <p className="rbac-muted">
                Nếu không chọn khóa nào, giáo viên được dạy theo phân công của lớp.
              </p>
              <div className="sc-course-list">
                {courses.map((c) => (
                  <label key={c.id}>
                    <input
                      name="course"
                      type="checkbox"
                      value={c.id}
                      defaultChecked={edit.item.courseIds.includes(c.id)}
                    />{' '}
                    {c.courseCode} · {c.title}
                  </label>
                ))}
              </div>
            </>
          ) : edit.kind === 'course' ? (
            <>
              <strong>{edit.item.title}</strong>
              <div className="rbac-field">
                <label htmlFor="required-equipment">Thiết bị, phân tách bằng dấu phẩy</label>
                <input
                  id="required-equipment"
                  name="equipment"
                  maxLength={500}
                  defaultValue={edit.item.requiredEquipment}
                  placeholder="Loa, máy chiếu"
                />
              </div>
              <p className="rbac-muted">
                Dùng đúng tên trong danh mục phòng. Hệ thống bỏ qua chữ hoa và chữ thường.
              </p>
            </>
          ) : (
            <>
              <strong>
                {edit.item.campusCode} · {edit.item.name}
              </strong>
              <div className="rbac-field">
                <label htmlFor="travel-minutes">Số phút tối thiểu để chuyển cơ sở</label>
                <input
                  id="travel-minutes"
                  type="number"
                  name="travel"
                  required
                  min={0}
                  max={1440}
                  defaultValue={edit.item.travelMinutes}
                />
              </div>
            </>
          )}
        </CatalogDialog>
      )}
    </section>
  );
}
