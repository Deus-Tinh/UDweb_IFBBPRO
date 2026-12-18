import { shouldClearAccessTokenOnHydrateError } from '@/features/auth/services/authService';
import {
  buildAuthModalHref,
  clearManualLogoutRedirect,
  isManualLogoutPending,
  markManualLogoutRedirect,
  parseAuthModalMode,
  resolvePostAuthDestination,
  sanitizeInternalReturnPath,
} from '@/features/auth/utils/authRedirect';
import {
  normalizeVietnamesePhone,
  REGISTER_PASSWORD_MIN_LENGTH,
  validateLoginInput,
  validateRegisterInput,
} from '@/features/auth/utils/authValidation';
import { HttpClientError } from '@/shared/services';

export function verifyAuthRedirectAndValidation(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`AUTH03 assertion failed: ${message}`);
    }
  };

  // 1. Phone normalization (0 or +84, spaces & hyphens stripped -> 0xxxxxxxxx[x])
  assert(
    normalizeVietnamesePhone('+84 912-345-678') === '0912345678',
    'Must normalize +84 phone with spaces and hyphens to 0912345678',
  );
  assert(
    normalizeVietnamesePhone('0912 345 678') === '0912345678',
    'Must normalize 0xxx phone with spaces to 0912345678',
  );
  assert(
    normalizeVietnamesePhone('+84-28-3838-9999') === '02838389999',
    'Must support 11-digit Vietnamese numbers starting with +84',
  );
  assert(normalizeVietnamesePhone('12345') === null, 'Must reject short phone numbers');
  assert(
    normalizeVietnamesePhone('84912345678') === null,
    'Must reject phone numbers not starting with 0 or +84',
  );

  // 2. Register validation (>= 8 chars, 1 uppercase, 1 special char, matching confirm, phone & email)
  assert(REGISTER_PASSWORD_MIN_LENGTH === 8, 'Register password min length must be 8');

  const validReg = validateRegisterInput({
    fullName: '  Nguyễn   Minh Khoa ',
    email: '  KHOA.HV@IFBBPRO.EDU.VN ',
    phone: '+84 918-777-888',
    password: 'Matkhau!',
    passwordConfirm: 'Matkhau!',
  });
  assert(validReg.valid, 'Valid 8-char password with uppercase + special char must pass');
  assert(
    validReg.normalized.fullName === 'Nguyễn Minh Khoa' &&
      validReg.normalized.email === 'khoa.hv@ifbbpro.edu.vn' &&
      validReg.normalized.phone === '0918777888',
    'Registration must normalize fullName, lowercase email, and 0xxx phone',
  );

  const shortPassReg = validateRegisterInput({
    fullName: 'Nguyễn Minh Khoa',
    email: 'khoa@ifbbpro.edu.vn',
    phone: '0918777888',
    password: 'Abc!123',
    passwordConfirm: 'Abc!123',
  });
  assert(
    !shortPassReg.valid && Boolean(shortPassReg.errors.password),
    'Registration must reject 7-char password (< 8 chars)',
  );

  const noUpperPassReg = validateRegisterInput({
    fullName: 'Nguyễn Minh Khoa',
    email: 'khoa@ifbbpro.edu.vn',
    phone: '0918777888',
    password: 'matkhau!123',
    passwordConfirm: 'matkhau!123',
  });
  assert(
    !noUpperPassReg.valid && Boolean(noUpperPassReg.errors.password),
    'Registration must reject password without an uppercase letter',
  );

  const noSpecialPassReg = validateRegisterInput({
    fullName: 'Nguyễn Minh Khoa',
    email: 'khoa@ifbbpro.edu.vn',
    phone: '0918777888',
    password: 'MatKhau1234',
    passwordConfirm: 'MatKhau1234',
  });
  assert(
    !noSpecialPassReg.valid && Boolean(noSpecialPassReg.errors.password),
    'Registration must reject password without a special character',
  );

  const spaceOnlyPass = validateRegisterInput({
    fullName: 'Nguyễn Minh Khoa',
    email: 'khoa@ifbbpro.edu.vn',
    phone: '0918777888',
    password: '        ',
    passwordConfirm: '        ',
  });
  assert(
    !spaceOnlyPass.valid && Boolean(spaceOnlyPass.errors.password),
    'Registration must reject whitespace-only password even if >= 8 chars',
  );

  const mismatchReg = validateRegisterInput({
    fullName: 'A',
    email: 'invalid-email',
    phone: '0123',
    password: 'MatKhau!1',
    passwordConfirm: 'KhacMatKhau!1',
  });
  assert(
    !mismatchReg.valid &&
      Boolean(mismatchReg.errors.fullName) &&
      Boolean(mismatchReg.errors.email) &&
      Boolean(mismatchReg.errors.phone) &&
      Boolean(mismatchReg.errors.passwordConfirm),
    'Registration must report field-level errors for fullName, email, phone, and passwordConfirm',
  );

  // 3. Login validation: MUST NOT block legacy accounts
  const legacyLogin = validateLoginInput({
    email: 'hv.an@ifbbpro.edu.vn',
    password: 'Ifbbpro@2026',
  });
  assert(legacyLogin.valid, 'Login validation must allow existing dev passwords');

  const invalidLogin = validateLoginInput({
    email: 'bad-email',
    password: '',
  });
  assert(
    !invalidLogin.valid &&
      Boolean(invalidLogin.errors.email) &&
      Boolean(invalidLogin.errors.password),
    'Login validation must flag invalid email and empty password',
  );

  // 4. URL-driven Auth Modal query + hash preservation
  assert(parseAuthModalMode('?auth=login') === 'login', 'Must parse ?auth=login');
  assert(
    parseAuthModalMode('?utm=1&auth=register') === 'register',
    'Must parse ?auth=register alongside other params',
  );
  assert(parseAuthModalMode('?auth=unknown') === null, 'Must ignore unknown auth param values');

  assert(
    buildAuthModalHref(
      { pathname: '/', search: '?course=ielts&page=2', hash: '#featured-courses' },
      'register',
    ) === '/?course=ielts&page=2&auth=register#featured-courses',
    'Opening modal must preserve existing query params and hash',
  );
  assert(
    buildAuthModalHref(
      { pathname: '/', search: '?course=ielts&auth=login&page=2', hash: '#consultation-register' },
      null,
    ) === '/?course=ielts&page=2#consultation-register',
    'Closing modal must remove only auth param while preserving other params and hash',
  );
  assert(
    buildAuthModalHref(
      { pathname: '/', search: '?utm=campaign&auth=login', hash: '#consultation-register' },
      null,
    ) === '/?utm=campaign#consultation-register',
    'Jumping to consultation from AuthModal must preserve query params and hash while clearing auth param',
  );
  assert(
    buildAuthModalHref({ pathname: '/', search: '?auth=login', hash: '' }, null) === '/',
    'Closing modal with no other params must leave clean pathname',
  );

  // 5. Internal return-path sanitization (anti-open-redirect & anti-loop)
  assert(sanitizeInternalReturnPath('/admin') === '/admin', 'Must accept /admin');
  assert(
    sanitizeInternalReturnPath('/teacher?tab=grades#top') === '/teacher?tab=grades#top',
    'Must preserve query & hash on valid internal return path',
  );
  assert(sanitizeInternalReturnPath('https://evil.com') === null, 'Must block external URLs');
  assert(sanitizeInternalReturnPath('//evil.com') === null, 'Must block protocol-relative URLs');
  assert(sanitizeInternalReturnPath('/\\evil.com') === null, 'Must block backslash bypasses');
  assert(sanitizeInternalReturnPath('/login') === null, 'Must block /login loop');
  assert(
    sanitizeInternalReturnPath('/?auth=login') === null,
    'Must block return paths containing auth modal query param',
  );

  // 6. Context-sensitive post-login / post-register destination resolution
  const stayHome = resolvePostAuthDestination('student', null);
  assert(stayHome.type === 'stay', 'Logging in from homepage without state.from must stay on page');

  const adminOk = resolvePostAuthDestination('admin', '/admin');
  assert(
    adminOk.type === 'redirect' && adminOk.to === '/admin',
    'Admin returning to /admin must redirect to /admin',
  );

  const staffTeacherReadOnly = resolvePostAuthDestination('staff', '/teacher');
  assert(
    staffTeacherReadOnly.type === 'redirect' && staffTeacherReadOnly.to === '/teacher',
    'Staff returning to /teacher (read-only allowed) must redirect to /teacher',
  );

  const studentToAdmin = resolvePostAuthDestination('student', '/admin');
  assert(
    studentToAdmin.type === 'forbidden' && studentToAdmin.attemptedPath === '/admin',
    'Student attempting /admin must resolve to /403 forbidden',
  );

  const teacherToStudent = resolvePostAuthDestination('teacher', '/student');
  assert(
    teacherToStudent.type === 'forbidden' && teacherToStudent.attemptedPath === '/student',
    'Teacher attempting /student must resolve to /403 forbidden',
  );

  // 7. Manual Workspace logout flag prevents ProtectedRoute from bouncing to /?auth=login
  clearManualLogoutRedirect();
  assert(!isManualLogoutPending(), 'Manual logout flag must default to false');
  markManualLogoutRedirect();
  assert(isManualLogoutPending(), 'Manual logout flag must be true after markManualLogoutRedirect');
  clearManualLogoutRedirect();
  assert(!isManualLogoutPending(), 'Manual logout flag must reset after clearManualLogoutRedirect');

  // 8. Token hydration error policy: only clear JWT on 401/403, NEVER wipe on 500/503/408/network errors
  assert(
    shouldClearAccessTokenOnHydrateError(new HttpClientError('Expired', 401)),
    'Must clear stored token on 401 Unauthorized',
  );
  assert(
    shouldClearAccessTokenOnHydrateError(new HttpClientError('Disabled', 403)),
    'Must clear stored token on 403 Forbidden',
  );
  assert(
    !shouldClearAccessTokenOnHydrateError(new HttpClientError('DB down', 500)),
    'Must preserve stored token on 500 server/DB error',
  );
  assert(
    !shouldClearAccessTokenOnHydrateError(new HttpClientError('Service unavailable', 503)),
    'Must preserve stored token on 503 error',
  );
  assert(
    !shouldClearAccessTokenOnHydrateError(new HttpClientError('Timeout', 408)),
    'Must preserve stored token on 408 timeout',
  );
  assert(
    !shouldClearAccessTokenOnHydrateError(new HttpClientError('Network offline', 0)),
    'Must preserve stored token on status 0 network error',
  );
}
