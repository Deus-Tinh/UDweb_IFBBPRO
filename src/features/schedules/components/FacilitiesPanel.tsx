import { useState } from 'react';
import { useCatalog } from '../hooks/useCatalog';
import { fetchFacilities } from '../services/facilities';
import { formatLocalMinute } from '../utils/rooms';
import { FacilityEditor, type FacilityEdit } from './FacilityEditor';
import './catalog.css';

export function FacilitiesPanel({ canEdit = false }: { canEdit?: boolean }) {
  const { data, error, reload } = useCatalog(fetchFacilities);
  const [campusId, setCampusId] = useState<number>();
  const [edit, setEdit] = useState<FacilityEdit>();
  const [notice, setNotice] = useState('');

  const campus = data?.campuses.find((c) => c.id === campusId) ?? data?.campuses[0];
  const rooms = data?.rooms.filter((room) => room.campusId === campus?.id) ?? [];

  return (
    <section className="rbac-card sc-catalog">
      <div className="sc-toolbar">
        <h2>Cơ sở &amp; phòng học</h2>
        {canEdit && data && (
          <button
            className="rbac-btn rbac-btn--outline"
            onClick={() => setEdit({ kind: 'campus' })}
          >
            Thêm cơ sở
          </button>
        )}
      </div>
      {notice && (
        <p role="status" className="rbac-alert rbac-alert--success">
          {notice}
        </p>
      )}
      {error ? (
        <div role="alert">
          {error}{' '}
          <button className="rbac-btn rbac-btn--outline" onClick={reload}>
            Thử lại
          </button>
        </div>
      ) : !data ? (
        <p role="status">Đang tải danh mục…</p>
      ) : !campus ? (
        <p className="rbac-muted">
          {canEdit
            ? 'Thêm cơ sở đầu tiên để bắt đầu tạo phòng học.'
            : 'Quản trị viên chưa khai báo cơ sở.'}
        </p>
      ) : (
        <>
          <div className="sc-toolbar">
            <div className="rbac-field">
              <label htmlFor="sc-campus">Cơ sở</label>
              <select
                id="sc-campus"
                value={campus.id}
                onChange={(event) => {
                  setCampusId(Number(event.target.value));
                  setNotice('');
                }}
              >
                {data.campuses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.campusCode} · {c.name}
                    {!c.active && ' (đã tắt)'}
                  </option>
                ))}
              </select>
            </div>
            {canEdit && (
              <div className="sc-actions">
                <button
                  className="rbac-btn rbac-btn--outline"
                  onClick={() => setEdit({ kind: 'campus', campus })}
                >
                  Sửa cơ sở
                </button>
                <button
                  className="rbac-btn rbac-btn--primary"
                  onClick={() => setEdit({ kind: 'room', campus })}
                >
                  Thêm phòng
                </button>
              </div>
            )}
          </div>
          {!campus.active && (
            <p className="rbac-muted">
              Cơ sở đã tắt. Tất cả phòng tại đây đều ngừng nhận lịch mới.
            </p>
          )}
          {rooms.length === 0 ? (
            <p className="rbac-muted">Cơ sở này chưa có phòng học.</p>
          ) : (
            <div className="rbac-table-wrap">
              <table className="rbac-table sc-room-table">
                <thead>
                  <tr>
                    <th>Phòng</th>
                    <th>Sức chứa</th>
                    <th>Thiết bị</th>
                    <th>Lịch ngừng sử dụng (giờ Việt Nam)</th>
                    {canEdit && <th>Thao tác</th>}
                  </tr>
                </thead>
                <tbody>
                  {rooms.map((room) => {
                    const closures = data.closures.filter((c) => c.roomId === room.id);
                    return (
                      <tr key={room.id}>
                        <td>
                          <strong>{room.roomCode}</strong>
                          {(!room.active || !campus.active) && (
                            <div className="rbac-tag rbac-tag--danger">Đã tắt</div>
                          )}
                        </td>
                        <td data-label="Sức chứa">{room.capacity} chỗ</td>
                        <td data-label="Thiết bị">{room.equipment || '—'}</td>
                        <td data-label="Lịch ngừng sử dụng (giờ Việt Nam)">
                          {closures.length === 0 && '—'}
                          {closures.map((closure) => (
                            <div key={closure.id} className="sc-closure">
                              <strong>
                                {formatLocalMinute(closure.startAt)} –{' '}
                                {formatLocalMinute(closure.endAt)}
                              </strong>
                              <div>{closure.reason}</div>
                              {canEdit && (
                                <div className="sc-actions">
                                  <button
                                    className="rbac-btn rbac-btn--sm rbac-btn--outline"
                                    onClick={() => setEdit({ kind: 'closure', room, closure })}
                                  >
                                    Sửa lịch
                                  </button>
                                  <button
                                    className="rbac-btn rbac-btn--sm rbac-btn--danger"
                                    onClick={() => setEdit({ kind: 'delete', room, closure })}
                                  >
                                    Xóa lịch
                                  </button>
                                </div>
                              )}
                            </div>
                          ))}
                        </td>
                        {canEdit && (
                          <td>
                            <div className="sc-actions">
                              <button
                                className="rbac-btn rbac-btn--sm rbac-btn--outline"
                                onClick={() => setEdit({ kind: 'room', campus, room })}
                              >
                                Sửa phòng
                              </button>
                              <button
                                className="rbac-btn rbac-btn--sm rbac-btn--outline"
                                onClick={() => setEdit({ kind: 'closure', room })}
                              >
                                Thêm lịch ngừng
                              </button>
                            </div>
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      {canEdit && edit && (
        <FacilityEditor
          edit={edit}
          onCancel={() => setEdit(undefined)}
          onSaved={(message, id) => {
            setEdit(undefined);
            setNotice(message);
            if (id) setCampusId(id);
            reload();
          }}
        />
      )}
    </section>
  );
}
