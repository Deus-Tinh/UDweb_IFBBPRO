import type { ReactNode } from 'react';
import { ArrowRight } from '@phosphor-icons/react';
import { PortalBreadcrumb } from '@/layouts/static/components/PortalBreadcrumb';
import type { PortalBreadcrumbItem } from '@/layouts/static/components/PortalBreadcrumb';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';

export interface PortalHeroStat {
  label: string;
  value: string | number;
}

export interface PortalHeroAction {
  label: string;
  href: string;
  variant?: 'primary' | 'outline' | 'white';
}

export interface PortalPageHeroProps {
  variant?: 'blue' | 'soft';
  eyebrow?: string;
  title: string;
  subtitle: string;
  stats?: readonly PortalHeroStat[];
  actions?: readonly PortalHeroAction[];
  breadcrumbItems?: readonly PortalBreadcrumbItem[];
  aside?: ReactNode;
}

function resolveActionClass(
  actionVariant: PortalHeroAction['variant'],
  heroVariant: 'blue' | 'soft',
): string {
  if (actionVariant === 'white') {
    return 'portal-btn portal-btn--white';
  }
  if (actionVariant === 'outline') {
    return heroVariant === 'blue'
      ? 'portal-btn portal-btn--ghost-light'
      : 'portal-btn portal-btn--outline';
  }
  return 'portal-btn portal-btn--primary';
}

export function PortalPageHero({
  variant = 'blue',
  eyebrow,
  title,
  subtitle,
  stats,
  actions,
  breadcrumbItems,
  aside,
}: PortalPageHeroProps) {
  const breadcrumbTone = variant === 'blue' ? 'light' : 'dark';

  return (
    <section className={`pp-hero pp-hero--${variant}`}>
      <div className="portal-container">
        {breadcrumbItems && breadcrumbItems.length > 0 && (
          <PortalBreadcrumb items={breadcrumbItems} tone={breadcrumbTone} />
        )}

        <div className="pp-hero__card">
          <div className={aside ? 'pp-hero__grid' : undefined}>
            <div className="pp-hero__main">
              {eyebrow && <span className="pp-hero__eyebrow">{eyebrow}</span>}
              <h1 className="pp-hero__title">{title}</h1>
              <p className="pp-hero__subtitle">{subtitle}</p>

              {actions && actions.length > 0 && (
                <div className="pp-hero__actions">
                  {actions.map((action, index) => (
                    <PortalSmartLink
                      key={`${action.href}-${action.label}`}
                      href={action.href}
                      className={resolveActionClass(action.variant, variant)}
                    >
                      <span>{action.label}</span>
                      {index === 0 && <ArrowRight size={15} weight="bold" aria-hidden="true" />}
                    </PortalSmartLink>
                  ))}
                </div>
              )}

              {stats && stats.length > 0 && (
                <div className="pp-hero__stats">
                  {stats.map((stat) => (
                    <div key={stat.label} className="pp-hero__stat">
                      <strong>{stat.value}</strong>
                      <span>{stat.label}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {aside && <div className="pp-hero__aside">{aside}</div>}
          </div>
        </div>
      </div>
    </section>
  );
}
