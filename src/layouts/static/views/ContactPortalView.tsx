import { useState } from 'react';
import type { FormEvent } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Buildings,
  Check,
  CheckCircle,
  Clock,
  EnvelopeSimple,
  MapPin,
  PhoneCall,
} from '@phosphor-icons/react';
import { PortalPageHero } from '@/layouts/static/components/PortalPageHero';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';
import { BRAND_CONTACT } from '@/layouts/static/data/portalData';
import {
  CAMPUS_LOCATIONS,
  CONSULTATION_CLASS_OPTIONS,
} from '@/layouts/static/data/portalPagesData';

type WizardStep = 1 | 2 | 3;

interface ContactWizardForm {
  fullName: string;
  gender: string;
  birthDate: string;
  email: string;
  phone: string;
  requestType: string;
  targetClass: string;
  preferredSlot: string;
  note: string;
}

const INITIAL_WIZARD_FORM: ContactWizardForm = {
  fullName: '',
  gender: '',
  birthDate: '',
  email: '',
  phone: '',
  requestType: 'Tư vấn lộ trình',
  targetClass: CONSULTATION_CLASS_OPTIONS[0] ?? '',
  preferredSlot: '',
  note: '',
};

const REQUEST_TYPE_OPTIONS: readonly string[] = [
  'Tư vấn lộ trình',
  'Đăng ký lớp đang mở',
  'Kiểm tra xếp lớp miễn phí',
  'Đăng ký thi thử',
  'Bảo lưu / chuyển lớp',
  'Khác',
];

const PREFERRED_SLOT_OPTIONS: readonly string[] = [
  'Sáng',
  'Chiều',
  'Tối 2-4-6',
  'Tối 3-5-7',
  'Cuối tuần',
];

const WIZARD_STEPS: readonly { step: WizardStep; label: string }[] = [
  { step: 1, label: 'Thông tin cá nhân' },
  { step: 2, label: 'Chương trình & Lịch học' },
  { step: 3, label: 'Xác nhận gửi' },
];

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PHONE_PATTERN = /^[0-9+\s.-]{9,15}$/;

const CONTACT_HERO_ACTIONS = [
  {
    label: `Gọi ${BRAND_CONTACT.hotline}`,
    href: BRAND_CONTACT.hotlineHref,
    variant: 'primary' as const,
  },
  {
    label: 'Gửi email ngay',
    href: `mailto:${BRAND_CONTACT.email}`,
    variant: 'outline' as const,
  },
];

const CONTACT_BREADCRUMB = [{ label: 'Trang chủ', href: '/' }, { label: 'Liên hệ' }];

export function ContactPortalView() {
  const [currentStep, setCurrentStep] = useState<WizardStep>(1);
  const [form, setForm] = useState<ContactWizardForm>(INITIAL_WIZARD_FORM);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submittedRequestName, setSubmittedRequestName] = useState<string | null>(null);

  const validateStepOne = (): string | null => {
    if (!form.fullName.trim()) {
      return 'Vui lòng nhập họ và tên.';
    }
    if (!form.gender) {
      return 'Vui lòng chọn giới tính.';
    }
    if (!form.email.trim() || !EMAIL_PATTERN.test(form.email.trim())) {
      return 'Vui lòng nhập địa chỉ email hợp lệ.';
    }
    if (!form.phone.trim() || !PHONE_PATTERN.test(form.phone.trim())) {
      return 'Số điện thoại chưa đúng định dạng (9–15 ký tự).';
    }
    return null;
  };

  const validateStepTwo = (): string | null => {
    if (!form.requestType) {
      return 'Vui lòng chọn nhu cầu hỗ trợ.';
    }
    if (!form.targetClass) {
      return 'Vui lòng chọn lớp hoặc chương trình quan tâm.';
    }
    return null;
  };

  const handleNextStep = () => {
    const validationError = currentStep === 1 ? validateStepOne() : validateStepTwo();
    if (validationError) {
      setErrorMessage(validationError);
      return;
    }
    setErrorMessage(null);
    setCurrentStep((prev) => (prev === 1 ? 2 : 3));
  };

  const handlePrevStep = () => {
    setErrorMessage(null);
    setCurrentStep((prev) => (prev === 3 ? 2 : 1));
  };

  const handleStepSelect = (targetStep: WizardStep) => {
    if (submittedRequestName) return;
    if (targetStep < currentStep) {
      setErrorMessage(null);
      setCurrentStep(targetStep);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (currentStep !== 3) {
      handleNextStep();
      return;
    }
    const stepOneError = validateStepOne();
    if (stepOneError) {
      setErrorMessage(stepOneError);
      setCurrentStep(1);
      return;
    }
    const stepTwoError = validateStepTwo();
    if (stepTwoError) {
      setErrorMessage(stepTwoError);
      setCurrentStep(2);
      return;
    }
    setErrorMessage(null);
    setSubmittedRequestName(form.fullName.trim());
  };

  const handleStartNewRequest = () => {
    setForm(INITIAL_WIZARD_FORM);
    setErrorMessage(null);
    setSubmittedRequestName(null);
    setCurrentStep(1);
  };

  return (
    <>
      <PortalPageHero
        variant="soft"
        eyebrow={BRAND_CONTACT.brandFull}
        title="Liên hệ tư vấn và hỗ trợ học viên"
        subtitle="Để lại thông tin theo 03 bước để bộ phận tuyển sinh sắp xếp kiểm tra xếp lớp miễn phí, giữ chỗ khóa học hoặc giải đáp thắc mắc học vụ."
        actions={CONTACT_HERO_ACTIONS}
        breadcrumbItems={CONTACT_BREADCRUMB}
      />

      {/* Biểu mẫu đăng ký & tư vấn 3 bước */}
      <section id="consultation-form" className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">ĐĂNG KÝ TRỰC TUYẾN</span>
              <h2 className="portal-section__title">Biểu mẫu đăng ký tư vấn &amp; xếp lớp</h2>
              <p className="portal-section__desc">
                Hoàn tất thông tin bên dưới để trung tâm phản hồi lịch tư vấn hoặc ca kiểm tra đầu
                vào trong vòng 24 giờ làm việc.
              </p>
            </div>
          </div>

          <div className="pp-wizard">
            <ol className="pp-stepper" aria-label="Tiến trình đăng ký tư vấn">
              {WIZARD_STEPS.map((item) => {
                const isActive = !submittedRequestName && currentStep === item.step;
                const isDone = submittedRequestName !== null || currentStep > item.step;

                return (
                  <li
                    key={item.step}
                    className={`pp-stepper__item${isActive ? ' is-active' : ''}${
                      isDone ? ' is-done' : ''
                    }`}
                    aria-current={isActive ? 'step' : undefined}
                  >
                    <button
                      type="button"
                      onClick={() => handleStepSelect(item.step)}
                      disabled={!isDone || submittedRequestName !== null}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.6rem',
                        background: 'transparent',
                        border: 'none',
                        padding: 0,
                        font: 'inherit',
                        color: 'inherit',
                        cursor: isDone && !submittedRequestName ? 'pointer' : 'default',
                        textAlign: 'left',
                      }}
                    >
                      <span className="pp-stepper__num">
                        {isDone ? <Check size={14} weight="bold" aria-hidden="true" /> : item.step}
                      </span>
                      <span>
                        {item.step}. {item.label}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>

            <form className="pp-wizard__body" onSubmit={handleSubmit} noValidate>
              {submittedRequestName ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
                  <p className="portal-form-msg portal-form-msg--success" role="status">
                    Đã ghi nhận yêu cầu tư vấn của <strong>{submittedRequestName}</strong> (chế độ
                    giao diện tĩnh — sẵn sàng kết nối bảng <code>consultation_requests</code> trên
                    MySQL XAMPP). Bộ phận tuyển sinh sẽ phản hồi trong vòng 24 giờ làm việc.
                  </p>
                  <div className="pp-wizard__actions">
                    <button
                      type="button"
                      className="portal-btn portal-btn--primary"
                      onClick={handleStartNewRequest}
                    >
                      <span>Tạo yêu cầu tư vấn mới</span>
                      <ArrowRight size={15} weight="bold" aria-hidden="true" />
                    </button>
                    <PortalSmartLink href="/courses" className="portal-btn portal-btn--outline">
                      Xem các khóa học đang mở
                    </PortalSmartLink>
                  </div>
                </div>
              ) : (
                <>
                  {currentStep === 1 && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      <div className="portal-field-row">
                        <div className="portal-field">
                          <label htmlFor="wizard-fullname">Họ và tên *</label>
                          <input
                            id="wizard-fullname"
                            type="text"
                            value={form.fullName}
                            onChange={(event) =>
                              setForm((prev) => ({ ...prev, fullName: event.target.value }))
                            }
                            placeholder="Nguyễn Minh An"
                            required
                          />
                        </div>
                        <div className="portal-field">
                          <label htmlFor="wizard-gender">Giới tính *</label>
                          <select
                            id="wizard-gender"
                            value={form.gender}
                            onChange={(event) =>
                              setForm((prev) => ({ ...prev, gender: event.target.value }))
                            }
                            required
                          >
                            <option value="">-- Chọn giới tính --</option>
                            <option value="Nam">Nam</option>
                            <option value="Nữ">Nữ</option>
                            <option value="Khác">Khác</option>
                          </select>
                        </div>
                      </div>

                      <div className="portal-field-row">
                        <div className="portal-field">
                          <label htmlFor="wizard-birthdate">Ngày sinh</label>
                          <input
                            id="wizard-birthdate"
                            type="date"
                            value={form.birthDate}
                            onChange={(event) =>
                              setForm((prev) => ({ ...prev, birthDate: event.target.value }))
                            }
                          />
                        </div>
                        <div className="portal-field">
                          <label htmlFor="wizard-phone">Điện thoại *</label>
                          <input
                            id="wizard-phone"
                            type="tel"
                            value={form.phone}
                            onChange={(event) =>
                              setForm((prev) => ({ ...prev, phone: event.target.value }))
                            }
                            placeholder="0901 234 567"
                            required
                          />
                        </div>
                      </div>

                      <div className="portal-field">
                        <label htmlFor="wizard-email">Email *</label>
                        <input
                          id="wizard-email"
                          type="email"
                          value={form.email}
                          onChange={(event) =>
                            setForm((prev) => ({ ...prev, email: event.target.value }))
                          }
                          placeholder="hocvien@email.com"
                          required
                        />
                      </div>
                    </div>
                  )}

                  {currentStep === 2 && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      <div className="portal-field-row">
                        <div className="portal-field">
                          <label htmlFor="wizard-request-type">Nhu cầu *</label>
                          <select
                            id="wizard-request-type"
                            value={form.requestType}
                            onChange={(event) =>
                              setForm((prev) => ({ ...prev, requestType: event.target.value }))
                            }
                            required
                          >
                            {REQUEST_TYPE_OPTIONS.map((option) => (
                              <option key={option} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div className="portal-field">
                          <label htmlFor="wizard-preferred-slot">Khung giờ mong muốn</label>
                          <select
                            id="wizard-preferred-slot"
                            value={form.preferredSlot}
                            onChange={(event) =>
                              setForm((prev) => ({ ...prev, preferredSlot: event.target.value }))
                            }
                          >
                            <option value="">Linh hoạt / Chưa xác định</option>
                            {PREFERRED_SLOT_OPTIONS.map((slot) => (
                              <option key={slot} value={slot}>
                                {slot}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>

                      <div className="portal-field">
                        <label htmlFor="wizard-target-class">Lớp / chương trình quan tâm *</label>
                        <select
                          id="wizard-target-class"
                          value={form.targetClass}
                          onChange={(event) =>
                            setForm((prev) => ({ ...prev, targetClass: event.target.value }))
                          }
                          required
                        >
                          {CONSULTATION_CLASS_OPTIONS.map((option) => (
                            <option key={option} value={option}>
                              {option}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="portal-field">
                        <label htmlFor="wizard-note">Ghi chú thêm</label>
                        <textarea
                          id="wizard-note"
                          rows={4}
                          value={form.note}
                          onChange={(event) =>
                            setForm((prev) => ({ ...prev, note: event.target.value }))
                          }
                          placeholder="Ví dụ: Mục tiêu điểm số, thời điểm dự kiến thi chứng chỉ hoặc câu hỏi cần tư vấn..."
                        />
                      </div>
                    </div>
                  )}

                  {currentStep === 3 && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--portal-muted)' }}>
                        Vui lòng kiểm tra lại thông tin trước khi gửi yêu cầu tư vấn tới bộ phận
                        tuyển sinh {BRAND_CONTACT.brandShort}.
                      </p>

                      <table className="pp-summary-table">
                        <tbody>
                          <tr>
                            <th scope="row">Họ và tên</th>
                            <td>{form.fullName}</td>
                          </tr>
                          <tr>
                            <th scope="row">Giới tính</th>
                            <td>{form.gender}</td>
                          </tr>
                          <tr>
                            <th scope="row">Ngày sinh</th>
                            <td>{form.birthDate || 'Chưa cung cấp'}</td>
                          </tr>
                          <tr>
                            <th scope="row">Email</th>
                            <td>{form.email}</td>
                          </tr>
                          <tr>
                            <th scope="row">Điện thoại</th>
                            <td>{form.phone}</td>
                          </tr>
                          <tr>
                            <th scope="row">Nhu cầu</th>
                            <td>{form.requestType}</td>
                          </tr>
                          <tr>
                            <th scope="row">Lớp / chương trình</th>
                            <td>{form.targetClass}</td>
                          </tr>
                          <tr>
                            <th scope="row">Khung giờ mong muốn</th>
                            <td>{form.preferredSlot || 'Linh hoạt / Chưa xác định'}</td>
                          </tr>
                          <tr>
                            <th scope="row">Ghi chú thêm</th>
                            <td>{form.note.trim() || 'Không có ghi chú thêm'}</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  )}

                  {errorMessage && (
                    <p
                      className="portal-form-msg portal-form-msg--error"
                      role="alert"
                      style={{ marginTop: '1rem' }}
                    >
                      {errorMessage}
                    </p>
                  )}

                  <div className="pp-wizard__actions">
                    {currentStep > 1 ? (
                      <button
                        type="button"
                        className="portal-btn portal-btn--outline"
                        onClick={handlePrevStep}
                      >
                        <ArrowLeft size={15} weight="bold" aria-hidden="true" />
                        <span>Quay lại</span>
                      </button>
                    ) : (
                      <span />
                    )}

                    {currentStep < 3 ? (
                      <button
                        key="wizard-next"
                        type="button"
                        className="portal-btn portal-btn--primary"
                        onClick={handleNextStep}
                      >
                        <span>Tiếp tục</span>
                        <ArrowRight size={15} weight="bold" aria-hidden="true" />
                      </button>
                    ) : (
                      <button
                        key="wizard-submit"
                        type="submit"
                        className="portal-btn portal-btn--orange"
                      >
                        <CheckCircle size={16} weight="bold" aria-hidden="true" />
                        <span>Gửi yêu cầu tư vấn</span>
                      </button>
                    )}
                  </div>
                </>
              )}
            </form>
          </div>
        </div>
      </section>

      {/* Hệ thống 2 cơ sở */}
      <section className="portal-section portal-section--tinted">
        <div className="portal-container">
          <div className="portal-section__bar">
            <div>
              <span className="portal-eyebrow">HỆ THỐNG CƠ SỞ</span>
              <h2 className="portal-section__title">Địa điểm học tập &amp; phòng thi máy</h2>
              <p className="portal-section__desc">
                Hai cơ sở đào tạo thuận tiện di chuyển tại TP. Hồ Chí Minh, bố trí quầy tư vấn và
                khu vực kiểm tra xếp lớp trực tiếp.
              </p>
            </div>
          </div>

          <div className="pp-grid-2">
            {CAMPUS_LOCATIONS.map((campus) => (
              <article key={campus.id} className="pp-campus-card">
                <div className="pp-campus-card__head">
                  <div>
                    <span className="portal-mono-code">{campus.code}</span>
                    <h3>{campus.name}</h3>
                  </div>
                  <Buildings size={24} weight="bold" color="#0d5ef4" aria-hidden="true" />
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                  <p
                    style={{
                      margin: 0,
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: '0.45rem',
                      fontSize: '0.9rem',
                    }}
                  >
                    <MapPin
                      size={16}
                      weight="bold"
                      color="#0d5ef4"
                      style={{ flexShrink: 0, marginTop: '0.18rem' }}
                      aria-hidden="true"
                    />
                    <span>{campus.address}</span>
                  </p>
                  <p
                    style={{
                      margin: 0,
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.45rem',
                      fontSize: '0.9rem',
                    }}
                  >
                    <PhoneCall size={16} weight="bold" color="#0d5ef4" aria-hidden="true" />
                    <span>{campus.phone}</span>
                  </p>
                  <p
                    style={{
                      margin: 0,
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: '0.45rem',
                      fontSize: '0.9rem',
                      color: 'var(--portal-muted)',
                    }}
                  >
                    <Clock
                      size={16}
                      weight="bold"
                      color="#0d5ef4"
                      style={{ flexShrink: 0, marginTop: '0.18rem' }}
                      aria-hidden="true"
                    />
                    <span>{campus.hours}</span>
                  </p>
                </div>

                <ul className="pp-campus-card__list">
                  {campus.facilities.map((facility) => (
                    <li key={facility}>
                      <CheckCircle size={15} weight="fill" color="#16a34a" aria-hidden="true" />
                      <span>{facility}</span>
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* 4 thẻ thông tin trung tâm */}
      <section className="portal-section">
        <div className="portal-container">
          <div className="portal-section__bar">
            <h2 className="portal-section__title">Thông tin liên hệ chính thức</h2>
          </div>

          <div className="pp-grid-4">
            <article className="pp-info-card">
              <span className="portal-contact-card__icon" aria-hidden="true">
                <MapPin size={22} weight="bold" />
              </span>
              <h3>Địa chỉ</h3>
              <p>{BRAND_CONTACT.address}</p>
            </article>

            <article className="pp-info-card">
              <span className="portal-contact-card__icon" aria-hidden="true">
                <PhoneCall size={22} weight="bold" />
              </span>
              <h3>Điện thoại - Hotline</h3>
              <p>
                <PortalSmartLink href={BRAND_CONTACT.hotlineHref} className="portal-inline-link">
                  {BRAND_CONTACT.hotline}
                </PortalSmartLink>
              </p>
            </article>

            <article className="pp-info-card">
              <span className="portal-contact-card__icon" aria-hidden="true">
                <EnvelopeSimple size={22} weight="bold" />
              </span>
              <h3>Email</h3>
              <p>
                <PortalSmartLink
                  href={`mailto:${BRAND_CONTACT.email}`}
                  className="portal-inline-link"
                >
                  {BRAND_CONTACT.email}
                </PortalSmartLink>
              </p>
            </article>

            <article className="pp-info-card">
              <span className="portal-contact-card__icon" aria-hidden="true">
                <Clock size={22} weight="bold" />
              </span>
              <h3>Khung giờ hỗ trợ</h3>
              <p>{BRAND_CONTACT.workingHours}</p>
            </article>
          </div>
        </div>
      </section>
    </>
  );
}
