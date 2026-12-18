export const REGISTER_PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_LENGTH = 128;

export type LoginFieldKey = 'email' | 'password';
export type RegisterFieldKey = 'fullName' | 'email' | 'phone' | 'password' | 'passwordConfirm';

export type FieldErrorMap<K extends string> = Partial<Record<K, string>>;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const UPPERCASE_CHAR_PATTERN = /\p{Lu}/u;
const SPECIAL_CHAR_PATTERN = /[^\p{L}\p{N}\s]/u;

function hasControlCharacters(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code <= 0x1f || code === 0x7f) {
      return true;
    }
  }
  return false;
}

/**
 * Chuẩn hóa số điện thoại Việt Nam bắt đầu bằng 0 hoặc +84,
 * loại bỏ khoảng trắng và dấu gạch ngang về định dạng thống nhất 0xxxxxxxxx[x] (10–11 chữ số).
 * Đồng bộ 1-1 với normalize_vn_phone() ở Backend PHP.
 */
export function normalizeVietnamesePhone(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return null;
  }
  let compact = trimmed.replace(/[\s-]+/g, '');
  if (!compact) {
    return null;
  }
  if (compact.startsWith('+84')) {
    compact = `0${compact.slice(3)}`;
  }
  if (!/^0\d{9,10}$/.test(compact)) {
    return null;
  }
  return compact;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface LoginValidationResult {
  valid: boolean;
  normalized: {
    email: string;
    password: string;
  };
  errors: FieldErrorMap<LoginFieldKey>;
}

/**
 * Validate form Đăng nhập:
 * Không áp điều kiện độ phức tạp của đăng ký mới để tương thích ngược với các tài khoản hiện có.
 */
export function validateLoginInput(input: LoginInput): LoginValidationResult {
  const email = input.email.trim().toLowerCase();
  const password = input.password;
  const errors: FieldErrorMap<LoginFieldKey> = {};

  if (!email) {
    errors.email = 'Vui lòng nhập email tài khoản.';
  } else if (email.length > 160 || !EMAIL_PATTERN.test(email)) {
    errors.email = 'Vui lòng nhập địa chỉ email hợp lệ.';
  }

  const passwordCharLen = Array.from(password).length;
  if (!password) {
    errors.password = 'Vui lòng nhập mật khẩu.';
  } else if (passwordCharLen > PASSWORD_MAX_LENGTH) {
    errors.password = `Mật khẩu không được vượt quá ${PASSWORD_MAX_LENGTH} ký tự.`;
  }

  return {
    valid: Object.keys(errors).length === 0,
    normalized: { email, password },
    errors,
  };
}

export interface RegisterInput {
  fullName: string;
  email: string;
  phone: string;
  password: string;
  passwordConfirm: string;
}

export interface RegisterValidationResult {
  valid: boolean;
  normalized: {
    fullName: string;
    email: string;
    phone: string;
    password: string;
    passwordConfirm: string;
  };
  errors: FieldErrorMap<RegisterFieldKey>;
}

/**
 * Validate form Đăng ký tài khoản học viên mới:
 * Bắt buộc mật khẩu từ 8 đến 128 ký tự (ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt),
 * SĐT Việt Nam (0 / +84) và khớp mật khẩu xác nhận.
 */
export function validateRegisterInput(input: RegisterInput): RegisterValidationResult {
  const fullName = input.fullName.trim().replace(/\s+/g, ' ');
  const email = input.email.trim().toLowerCase();
  const normalizedPhone = normalizeVietnamesePhone(input.phone);
  const password = input.password;
  const passwordConfirm = input.passwordConfirm;

  const errors: FieldErrorMap<RegisterFieldKey> = {};

  const nameCharLen = Array.from(fullName).length;
  if (!fullName) {
    errors.fullName = 'Vui lòng nhập họ và tên học viên.';
  } else if (nameCharLen < 2 || nameCharLen > 120 || hasControlCharacters(fullName)) {
    errors.fullName = 'Họ và tên phải có từ 2 đến 120 ký tự hợp lệ.';
  }

  if (!email) {
    errors.email = 'Vui lòng nhập địa chỉ email.';
  } else if (email.length > 160 || !EMAIL_PATTERN.test(email)) {
    errors.email = 'Vui lòng nhập địa chỉ email hợp lệ.';
  }

  if (!input.phone.trim()) {
    errors.phone = 'Vui lòng nhập số điện thoại liên hệ.';
  } else if (!normalizedPhone) {
    errors.phone = 'Số điện thoại phải bắt đầu bằng 0 hoặc +84 và gồm 10–11 chữ số.';
  }

  const passCharLen = Array.from(password).length;
  if (!password || !password.trim()) {
    errors.password = 'Vui lòng nhập mật khẩu.';
  } else if (
    passCharLen < REGISTER_PASSWORD_MIN_LENGTH ||
    passCharLen > PASSWORD_MAX_LENGTH ||
    !UPPERCASE_CHAR_PATTERN.test(password) ||
    !SPECIAL_CHAR_PATTERN.test(password)
  ) {
    errors.password = `Mật khẩu phải có từ ${REGISTER_PASSWORD_MIN_LENGTH} đến ${PASSWORD_MAX_LENGTH} ký tự, gồm ít nhất 1 chữ cái in hoa và 1 ký tự đặc biệt.`;
  }

  if (!passwordConfirm) {
    errors.passwordConfirm = 'Vui lòng nhập lại mật khẩu xác nhận.';
  } else if (password !== passwordConfirm) {
    errors.passwordConfirm = 'Mật khẩu xác nhận không khớp với mật khẩu đã nhập.';
  }

  return {
    valid: Object.keys(errors).length === 0,
    normalized: {
      fullName,
      email,
      phone: normalizedPhone ?? '',
      password,
      passwordConfirm,
    },
    errors,
  };
}
