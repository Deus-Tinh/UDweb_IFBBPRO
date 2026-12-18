import {
  ContactNewsAndCtaSection,
  FeaturedCoursesSection,
  HeroAndPromoSection,
  ProgramsAndAboutSection,
  SupportAndExamsSection,
  TrustAndGallerySection,
} from '@/layouts/static';

export function HomePage() {
  return (
    <>
      <HeroAndPromoSection />
      <ProgramsAndAboutSection />
      <FeaturedCoursesSection />
      <TrustAndGallerySection />
      <SupportAndExamsSection />
      <ContactNewsAndCtaSection />
    </>
  );
}
