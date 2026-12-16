import { IconClockHour4, IconPencilExclamation } from '@tabler/icons-react';
import './ReviewChip.css';

/** The two awaiting states only (MASTER.md, Semantic status colors). A reviewed Exit has no chip. */
export function ReviewChip({ status }: { status: string }) {
  if (status === 'awaiting') {
    return <span className="review-chip review-chip-pending"><IconClockHour4 size={16} aria-hidden />بانتظار المراجعة</span>;
  }
  if (status === 'awaiting_edited') {
    return <span className="review-chip review-chip-edited"><IconPencilExclamation size={16} aria-hidden />عُدّلت، بانتظار المراجعة</span>;
  }
  return null;
}
