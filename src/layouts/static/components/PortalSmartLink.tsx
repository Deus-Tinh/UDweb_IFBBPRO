import type { AnchorHTMLAttributes, ReactNode } from 'react';
import { Link } from 'react-router-dom';

export interface PortalSmartLinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  href: string;
  children: ReactNode;
}

/**
 * Liên kết thông minh cho cổng thông tin tĩnh: dùng React Router `Link` cho đường dẫn nội bộ
 * bắt đầu bằng `/`, giữ thẻ `<a>` cho `tel:`, `mailto:`, `#anchor` hoặc URL ngoài.
 */
export function PortalSmartLink({ href, children, ...rest }: PortalSmartLinkProps) {
  if (href.startsWith('/')) {
    return (
      <Link to={href} {...rest}>
        {children}
      </Link>
    );
  }

  return (
    <a href={href} {...rest}>
      {children}
    </a>
  );
}
