import { useAuth } from '../auth/AuthProvider';
import { formatNumber } from '../format';
import { useReviewCount } from './useReviewCount';
import './review.css';

/** The count on the المراجعة menu item. Admin and Accountant only: for a clerk it renders nothing and asks nothing. */
export function ReviewBadge() {
  const { state } = useAuth();
  const staff = state.status === 'signedIn' && state.user.role !== 'clerk';
  const count = useReviewCount(staff).data?.count ?? 0;
  if (!staff || count <= 0) return null;
  return (
    <span className="review-badge" data-testid="review-badge">
      <span aria-hidden>{formatNumber(count)}</span>
      <span className="rt-sr">{`(${formatNumber(count)} بانتظار المراجعة)`}</span>
    </span>
  );
}
