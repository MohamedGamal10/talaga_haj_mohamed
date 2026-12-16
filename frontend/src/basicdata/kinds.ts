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

/** What differs per kind; the wording that follows a pattern is built from `noun` (and `the` = «ال» + noun) in `kindOf`. */
interface Spec {
  kind: AddKind;
  noun: string;
  tab: string;
  path: Kind['path'];
  hasPhone: boolean;
  /** Whether two records may share a name (then a repeat is asked about before saving). */
  repeatable: boolean;
  empty: string;
  none: string;
}

function build({ noun, repeatable, ...rest }: Spec): Kind {
  const the = `ال${noun}`;
  return {
    ...rest,
    addLabel: `إضافة ${noun}`,
    addTitle: `إضافة ${noun}`,
    editTitle: `تعديل ${noun}`,
    deleteTitle: `حذف ${noun}`,
    deleteQuestion: `هل تريد حذف هذا ${the}؟ لا يمكن التراجع.`,
    ask: repeatable ? `يوجد ${noun} بنفس الاسم، هل تريد المتابعة؟` : null,
    searchLabel: `بحث في ${rest.tab}`,
  };
}

const SPECS: readonly Spec[] = [
  { kind: 'seller', noun: 'بائع', tab: 'البائعين', path: '/api/sellers', hasPhone: true, repeatable: true, empty: 'لا يوجد بائعون مطابقون', none: 'لا يوجد بائعون بعد' },
  { kind: 'buyer', noun: 'مشتري', tab: 'المشترين', path: '/api/buyers', hasPhone: true, repeatable: true, empty: 'لا يوجد مشترون مطابقون', none: 'لا يوجد مشترون بعد' },
  { kind: 'potato_type', noun: 'نوع', tab: 'الأنواع', path: '/api/potato-types', hasPhone: false, repeatable: false, empty: 'لا توجد أنواع مطابقة', none: 'لا توجد أنواع بعد' },
];

export const KINDS: readonly Kind[] = SPECS.map(build);

export const kindOf = (kind: AddKind): Kind => {
  const found = KINDS.find((k) => k.kind === kind);
  if (!found) throw new Error(`unknown kind ${kind}`);
  return found;
};

export interface Row { id: number; name: string; phone?: string | null }
