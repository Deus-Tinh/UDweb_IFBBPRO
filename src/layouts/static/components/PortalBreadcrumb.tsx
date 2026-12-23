import { CaretRight } from '@phosphor-icons/react';
import { PortalSmartLink } from '@/layouts/static/components/PortalSmartLink';

export interface PortalBreadcrumbItem {
  label: string;
  href?: string;
}

export interface PortalBreadcrumbProps {
  items: readonly PortalBreadcrumbItem[];
  tone?: 'light' | 'dark';
}

export function PortalBreadcrumb({ items, tone = 'light' }: PortalBreadcrumbProps) {
  if (items.length === 0) return null;

  return (
    <nav className={`pp-breadcrumb pp-breadcrumb--${tone}`} aria-label="Đường dẫn">
      <ol>
        {items.map((item, index) => {
          const isLast = index === items.length - 1;
          return (
            <li key={`${item.label}-${index}`}>
              {item.href && !isLast ? (
                <PortalSmartLink href={item.href}>{item.label}</PortalSmartLink>
              ) : (
                <span
                  className={isLast ? 'pp-breadcrumb__current' : undefined}
                  aria-current={isLast ? 'page' : undefined}
                >
                  {item.label}
                </span>
              )}
              {!isLast && (
                <CaretRight
                  size={13}
                  weight="bold"
                  className="pp-breadcrumb__sep"
                  aria-hidden="true"
                />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
