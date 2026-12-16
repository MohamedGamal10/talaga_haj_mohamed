import type { AddKind } from '../forms/AddFromForm';

export interface Kind {
  kind: AddKind;
  /** Tab text and list label. */
  tab: string;
  path: '/api/sellers' | '/api/buyers' | '/api/potato-types';
  hasPhone: boolean;
  addLabel: string;
  addTitle: string;
  editTitle: string;
  deleteTitle: string;
  deleteQuestion: string;
  /** The question for a name that another Seller/Buyer already has (same words as the add-from-form prompt). */
  ask: string | null;
  searchLabel: string;
  empty: string;
  none: string;
}

export const KINDS: readonly Kind[] = [
  {
    kind: 'seller', tab: 'البائعين', path: '/api/sellers', hasPhone: true, addLabel: 'إضافة بائع', addTitle: 'إضافة بائع', editTitle: 'تعديل بائع',
    deleteTitle: 'حذف بائع', deleteQuestion: 'هل تريد حذف هذا البائع؟ لا يمكن التراجع.', ask: 'يوجد بائع بنفس الاسم، هل تريد المتابعة؟',
    searchLabel: 'بحث في البائعين', empty: 'لا يوجد بائعون مطابقون', none: 'لا يوجد بائعون بعد',
  },
  {
    kind: 'buyer', tab: 'المشترين', path: '/api/buyers', hasPhone: true, addLabel: 'إضافة مشتري', addTitle: 'إضافة مشتري', editTitle: 'تعديل مشتري',
    deleteTitle: 'حذف مشتري', deleteQuestion: 'هل تريد حذف هذا المشتري؟ لا يمكن التراجع.', ask: 'يوجد مشتري بنفس الاسم، هل تريد المتابعة؟',
    searchLabel: 'بحث في المشترين', empty: 'لا يوجد مشترون مطابقون', none: 'لا يوجد مشترون بعد',
  },
  {
    kind: 'potato_type', tab: 'الأنواع', path: '/api/potato-types', hasPhone: false, addLabel: 'إضافة نوع', addTitle: 'إضافة نوع', editTitle: 'تعديل نوع',
    deleteTitle: 'حذف نوع', deleteQuestion: 'هل تريد حذف هذا النوع؟ لا يمكن التراجع.', ask: null,
    searchLabel: 'بحث في الأنواع', empty: 'لا توجد أنواع مطابقة', none: 'لا توجد أنواع بعد',
  },
];

export interface Row { id: number; name: string; phone?: string | null }
