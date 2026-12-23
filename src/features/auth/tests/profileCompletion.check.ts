import { computeLocalProfileCompletion } from '../utils/profileCompletion';

export function verifyProfileCompletion(): void {
  const assert = (cond: boolean, message: string) => {
    if (!cond) {
      throw new Error(`profileCompletion assertion failed: ${message}`);
    }
  };

  // 1. Student: 4 required fields; optional idCardNumber MUST NOT affect denominator.
  const stHalf = computeLocalProfileCompletion('student', {
    fullName: 'Nguyễn Gia An',
    phone: '0912000111',
    department: null,
    address: null,
    bio: null,
    studentProfile: {
      id: 1,
      studentCode: 'HV-001',
      phone: '0912000111',
      dateOfBirth: null,
      idCardNumber: '079205001234',
      address: null,
      status: 'active',
    },
    teacherProfile: null,
  });
  assert(stHalf.completionPercent === 50, `Expected 50%, got ${stHalf.completionPercent}%`);
  assert(
    stHalf.missingFields.length === 2 &&
      stHalf.missingFields[0] === 'dateOfBirth' &&
      stHalf.missingFields[1] === 'address',
    'Expected missingFields [dateOfBirth, address]',
  );

  const stFull = computeLocalProfileCompletion('student', {
    fullName: 'Nguyễn Gia An',
    phone: '0912000111',
    department: null,
    address: '128 Nguyễn Văn Cừ',
    bio: null,
    studentProfile: {
      id: 1,
      studentCode: 'HV-001',
      phone: '0912000111',
      dateOfBirth: '2005-04-12',
      idCardNumber: null,
      address: '128 Nguyễn Văn Cừ',
      status: 'active',
    },
    teacherProfile: null,
  });
  assert(stFull.completionPercent === 100, `Expected 100%, got ${stFull.completionPercent}%`);
  assert(stFull.missingFields.length === 0, 'Expected no missing fields');

  // 2. Teacher: 5 required fields.
  const tcPartial = computeLocalProfileCompletion('teacher', {
    fullName: 'ThS. Trần Lan Anh',
    phone: '0908111222',
    department: null,
    address: null,
    bio: null,
    studentProfile: null,
    teacherProfile: {
      id: 1,
      teacherCode: 'GV-001',
      phone: '0908111222',
      specialization: 'IELTS',
      qualification: null,
      address: null,
      bio: null,
      isActive: true,
    },
  });
  assert(tcPartial.completionPercent === 60, `Expected 60%, got ${tcPartial.completionPercent}%`);
  assert(
    tcPartial.missingFields.length === 2 &&
      tcPartial.missingFields[0] === 'qualification' &&
      tcPartial.missingFields[1] === 'bio',
    'Expected missingFields [qualification, bio]',
  );

  // 3. Staff: 4 required fields.
  const staffPartial = computeLocalProfileCompletion('staff', {
    fullName: 'Trần Thị Minh Thư',
    phone: null,
    department: 'Phòng Học vụ',
    address: null,
    bio: null,
    studentProfile: null,
    teacherProfile: null,
  });
  assert(
    staffPartial.completionPercent === 50,
    `Expected 50%, got ${staffPartial.completionPercent}%`,
  );
  assert(
    staffPartial.missingFields.length === 2 &&
      staffPartial.missingFields[0] === 'phone' &&
      staffPartial.missingFields[1] === 'address',
    'Expected missingFields [phone, address]',
  );
}
