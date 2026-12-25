export const CERTIFICATES_FEATURE_KEY = 'certificates' as const;

export { CertificatesPanel } from './components/CertificatesPanel';
export type {
  CertificateClassOption,
  CertificatesPanelProps,
} from './components/CertificatesPanel';
export {
  fetchCertificateEligibility,
  fetchCertificates,
  issueCertificate,
  revokeCertificate,
  verifyCertificateCode,
} from './services/certificatesApi';
export type {
  CertificateEligibilityResult,
  CertificateEligibilityRow,
  CertificateListResult,
  CertificateRow,
  CertificateStatus,
  CertificateVerifyResult,
} from './types/certificates.types';
