# Design System Master File

> **LOGIC:** When building a specific page, first check `design-system/alomda/pages/[page-name].md`.
> If that file exists, its rules **override** this Master file.
> If not, strictly follow the rules below.
>
> The **Overrides** section at the end lists every change made by hand to the generated file. Where a value was changed, the generated value is kept there for reference.

---

**Project:** Alomda (ثلاجة الحاج محمد حميدة): Phase 3 frontend
**Generated:** 2026-12-15 by ui-ux-pro-max 2.15.0 (`--design-system --persist --tokens css`), then edited by hand (see Overrides)
**Query:** `inventory accounting operations back-office`
**Category:** Inventory & Stock Management
**Token files:** `tokens.json` (W3C Design Tokens Community Group JSON) and `tokens.css` (`:root` custom properties). Both are edited by hand to match this file.
**Design Dials:** Variance 3/10 (Centered / Minimal) | Motion 2/10 (Subtle) | Density 6/10 (Standard)
**Stack:** Vite + React + TypeScript + Mantine. ui-ux-pro-max has no Mantine stack, so this is its React output; see **Mantine theme mapping**.

---

## Global Rules

### Direction and language

- `<html lang="ar" dir="rtl">`, plus Mantine `DirectionProvider` with `initialDirection="rtl"`.
- Use **logical CSS properties only**: `margin-inline-start`, `padding-inline-end`, `inset-inline-start`, `border-inline-start`, `text-align: start | end`. Never `left` or `right` in component styles.
- The start side is the right. The side menu sits on the right on laptops; drawers open from the right.
- **Mirror directional icons**: back and forward arrows, chevrons in breadcrumbs and pagination, "next" and "previous". Do **not** mirror icons with no direction: ⋮ (dots), check, x, plus, search, printer, user, calendar, trash, pencil.

### Color Palette

| Role | Hex | CSS Variable |
|------|-----|--------------|
| Primary | `#334155` | `--color-primary` |
| On Primary | `#FFFFFF` | `--color-on-primary` |
| Secondary | `#475569` | `--color-secondary` |
| On Secondary | `#FFFFFF` | `--color-on-secondary` |
| Accent/CTA | `#047857` *(override)* | `--color-accent` |
| On Accent/CTA | `#FFFFFF` *(override)* | `--color-on-accent` |
| Background | `#F8FAFC` | `--color-background` |
| Foreground | `#0F172A` | `--color-foreground` |
| Card | `#FFFFFF` | `--color-card` |
| Card Foreground | `#0F172A` | `--color-card-foreground` |
| Muted | `#F2F3F4` | `--color-muted` |
| Muted Foreground | `#475569` | `--color-muted-foreground` |
| Border (dividers) | `#E6E8EA` | `--color-border` |
| Input border *(added)* | `#64748B` | `--color-input-border` |
| Destructive | `#DC2626` | `--color-destructive` |
| On Destructive | `#FFFFFF` | `--color-on-destructive` |
| Ring | `#334155` | `--color-ring` |

**Color Notes:** Industrial slate + stock green.

### Semantic status colors *(added)*

Every status uses a light background, dark text, and a solid color for borders, dots and filled buttons. Each text/background pair was checked against WCAG AA (4.5:1). **Never use color alone:** every status chip also has its Arabic label, and an icon where listed.

| Meaning | Arabic label | Text | Background | Solid | Contrast (text/bg) | Tabler icon | Tokens |
|---|---|---|---|---|---|---|---|
| Review: **pending** (Exit awaiting review) | بانتظار المراجعة | `#92400E` | `#FEF3C7` | `#D97706` | 6.37 | `IconClockHour4` | `--color-review-pending-*` |
| Review: **pending, edited again** (back in the queue after a clerk edit) | عُدّلت، بانتظار المراجعة | `#92400E` | `#FDE68A` | `#D97706` | 5.69 | `IconPencilExclamation` | `--color-review-edited-*` |
| Review action: **price** (button and success message only, no chip) | تسعير | `#1E40AF` | `#DBEAFE` | `#2563EB` | 7.15 | `IconCurrencyPound` | `--color-review-priced-*` |
| Review action: **confirm** (button and success message only, no chip) | تأكيد | `#065F46` | `#D1FAE5` | `#047857` | 6.78 | `IconCircleCheck` | `--color-review-confirmed-*` |
| **Stock override** (Admin only, logged) | تجاوز المخزون | `#5B21B6` | `#EDE9FE` | `#6D28D9` (white text: 7.10) | 7.57 | `IconAlertTriangle` | `--color-override-*` |
| **Danger / delete** | حذف | `#B91C1C` | `#FEE2E2` | `#DC2626` (white text: 4.83) | 5.30 | `IconTrash` | `--color-danger-*` |
| **Success** | تم الحفظ | `#065F46` | `#D1FAE5` | `#047857` (white text: 5.48) | 6.78 | `IconCheck` | `--color-success-*` |

Rules:
- **Status chips exist only for the two awaiting states** (بانتظار المراجعة, عُدّلت، بانتظار المراجعة). A reviewed exit has no chip: the backend has no priced or confirmed state (ADR 0002). Blue and green are used only on the «تسعير» and «تأكيد» buttons of the Review queue and their success messages. (Decided in the Phase 3 grilling, Q8.)
- **Stock override is violet, not red or amber.** Red means destroy; amber means waiting for the Accountant. An override is a deliberate Admin exception, so it gets its own color. The override confirm dialog uses a violet solid button labeled with the action (e.g. «حفظ مع تجاوز المخزون»), never a generic «موافق».
- Delete always goes through a confirm dialog whose confirm button is the red solid button; the cancel button gets the initial focus.
- Success feedback is a short notification (Mantine `notifications`), not a modal.
- The review badge on the menu (count of exits awaiting review) is `#B45309` with white bold text (5.02:1). Don't use the pending solid `#D97706` behind white text (3.19:1, fails AA for small text).

### Typography *(override)*

- **Font:** **Cairo** only, for headings and body. Self-hosted woff2 files in the repo (Cairo is under the SIL Open Font License); **no Google Fonts and no CDN**. The laptop build must work with no internet.
- `@font-face` with `font-display: swap`, Arabic and Latin subsets. Cairo ships as a variable font (weights 200–1000), so one file can cover all weights; otherwise use 400, 600 and 700 only.
- Fallback stack: `Cairo, "Segoe UI", Tahoma, Arial, sans-serif`.
- Scale (rem, root 16 px): body 1rem (never under 16 px on phones), small 0.875rem, labels 0.875rem / 600, h1 1.5rem, h2 1.25rem, h3 1.125rem; headings 700. Line height 1.6 for body (Arabic needs more room than Latin), 1.3 for headings.
- No letter-spacing on Arabic text, ever (it breaks the joined letters).

### Numbers *(added)*

- Display with `Intl.NumberFormat('ar-EG')`: Arabic-Indic digits (٠١٢٣٤٥٦٧٨٩). Store and send plain numbers.
- Money: always 2 decimals (`minimumFractionDigits: 2, maximumFractionDigits: 2`). Weights in kg, up to 2 decimals, no trailing zeros. Sacks and counts are integers.
- Create the formatters once and share them; don't build an `Intl.NumberFormat` per cell.
- In tables, every numeric column aligns to the **end** of the cell (left, in RTL) so the digits line up, with `font-variant-numeric: tabular-nums` and `white-space: nowrap` (a number never wraps). The column header aligns the same way as its numbers.
- Wrap numbers inside running Arabic text in `<bdi>` (or `unicode-bidi: isolate`) so a negative sign or a unit doesn't jump to the wrong side.
- Inputs for weight and price: `inputMode="decimal"`, and accept both Arabic-Indic and Western digits as typed. Show the live total (weight × price) under the price field, formatted as money.
- Units go in the column header or the field label, never after each number: «الوزن (كجم)», «السعر (جنيه/كجم)», «الإجمالي (جنيه)». (Decided, Q12.)

### Breakpoints *(override)*

Mobile-first: base styles are for the phone; each breakpoint adds layout for wider screens.

| Name | Min width | Device | Layout |
|---|---|---|---|
| (base) | 0 | Phone, designed at **375 px** | One column, bottom tab bar or burger menu, forms full-screen, tables become cards |
| `xs` | 375 px | Small phone and up | Minimum design width; nothing may scroll sideways at 375 |
| `sm` | **768 px** | Tablet portrait | Two columns where useful, collapsible side menu, forms in a modal or drawer, tables scroll sideways with the first column fixed |
| `md` | **1024 px** | Tablet landscape | Filters inline |
| `lg` | 1200 px | Laptop | Fixed side menu on the right (from `REWRITE_PLAN.md`) |
| `xl` | **1366 px** | Laptop (test width) | Full tables; content max width 1320 px |

Check every page at **375, 768, 1024 and 1366 px**.

### Touch targets *(override)*

- Every button, menu item, tappable row, checkbox and icon button is at least **44 × 44 px**, with at least 8 px between targets. Inputs and buttons are 44 px tall on every screen size (Mantine `size="md"` for inputs and buttons, `ActionIcon` size 44).
- Edit and delete sit in a "⋮" menu (`IconDotsVertical`), never as two small icons side by side. The ⋮ button has an Arabic `aria-label` («إجراءات»).
- On phones, the form's submit button is fixed at the bottom, full width, above the safe area (`env(safe-area-inset-bottom)`).

### Icons *(override)*

- **Tabler icons** (`@tabler/icons-react`, the set Mantine's own docs use). One set only; no emoji as icons, anywhere.
- Default size 20 px inside 44 px targets, stroke 1.75. Icon-only buttons always have an Arabic `aria-label`; icons next to a text label are `aria-hidden`.
- Suggested names: menu ⋮ `IconDotsVertical`, edit `IconPencil`, delete `IconTrash`, add `IconPlus`, filter «تصفية» `IconFilter`, search `IconSearch`, entries «دخول» `IconPackageImport`, exits «خروج» `IconPackageExport`, review queue `IconClipboardCheck`, reports `IconChartBar`, admin `IconSettings`, users `IconUsers`, logout `IconLogout`, back `IconArrowRight` (in RTL "back" points right; mirror rule above).

### Spacing Variables

*Density: 6/10 — Standard*

| Token | Value | Usage |
|-------|-------|-------|
| `--space-xs` | `4px` / `0.25rem` | Tight gaps |
| `--space-sm` | `8px` / `0.5rem` | Icon gaps, inline spacing, minimum gap between touch targets |
| `--space-md` | `16px` / `1rem` | Standard padding, phone page padding |
| `--space-lg` | `24px` / `1.5rem` | Section padding, tablet/laptop page padding |
| `--space-xl` | `32px` / `2rem` | Large gaps |
| `--space-2xl` | `48px` / `3rem` | Section margins |
| `--space-3xl` | `64px` / `4rem` | Rarely used (no hero sections in this app) |

### Shadow Depths

| Level | Value | Usage |
|-------|-------|-------|
| `--shadow-sm` | `0 1px 2px rgba(0,0,0,0.05)` | Cards, table container |
| `--shadow-md` | `0 4px 6px rgba(0,0,0,0.1)` | Menus, dropdowns |
| `--shadow-lg` | `0 10px 15px rgba(0,0,0,0.1)` | Modals, drawers |
| `--shadow-xl` | `0 20px 25px rgba(0,0,0,0.15)` | Not used |

### Radius

`--radius-sm` 4px (chips, badges), `--radius-md` 8px (buttons, inputs, cards), `--radius-lg` 12px (modals, drawers).

---

## Component Specs

The CSS below shows intent; in the app these become Mantine theme settings and component props (see **Mantine theme mapping**), not hand-written classes.

### Buttons

```css
/* Primary Button (main action of a page or form: «حفظ», «إضافة دخول») */
.btn-primary {
  background: var(--color-accent);      /* #047857 */
  color: var(--color-on-accent);        /* #FFFFFF */
  min-block-size: 44px;
  padding-block: 10px;
  padding-inline: 20px;
  border-radius: 8px;
  font-weight: 600;
  transition: background-color 150ms ease;
  cursor: pointer;
}

.btn-primary:hover { background: #065F46; }   /* no transform: no layout shift */

/* Secondary Button */
.btn-secondary {
  background: transparent;
  color: #334155;
  border: 1px solid #334155;
  min-block-size: 44px;
  padding-inline: 20px;
  border-radius: 8px;
  font-weight: 600;
  transition: background-color 150ms ease;
  cursor: pointer;
}

/* Danger Button: only inside the delete confirm dialog */
.btn-danger { background: var(--color-destructive); color: var(--color-on-destructive); }

/* Override Button: only inside the stock-override confirm dialog (Admin) */
.btn-override { background: var(--color-override-solid); color: #FFFFFF; }
```

One primary button per view. Disabled buttons keep their label readable and show a spinner while saving (`loading` prop); never disable without a visible reason.

### Cards (phone rows of `ResponsiveTable`, report summary cards)

```css
.card {
  background: var(--color-card);       /* #FFFFFF, on the #F8FAFC page */
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 16px;
  box-shadow: var(--shadow-sm);
}
```

No hover lift and no `cursor: pointer` on a card unless the whole card opens something. The phone row card shows: date, seller, type, weight, sacks, a status chip when there is one, and the ⋮ menu at the inline end of its first line.

### Tables (`ResponsiveTable`)

- Laptop: full table, sticky header, row height at least 44 px, zebra off, 1px row dividers `--color-border`.
- Tablet: horizontal scroll inside the table container (not the page), first column fixed at the inline start.
- Phone: each row becomes a card (above). Pagination at the bottom with 44 px buttons.
- Numeric columns: end-aligned, tabular, no wrap (see **Numbers**). Text columns: start-aligned.
- Empty state: a short Arabic sentence and, where it makes sense, the primary action. Loading: skeleton rows, not a spinner on a blank page.

### Inputs

```css
.input {
  min-block-size: 44px;
  padding-inline: 12px;
  border: 1px solid var(--color-input-border);   /* #64748B: 4.76:1 on white, meets 3:1 for controls */
  border-radius: 8px;
  font-size: 16px;                               /* 16px stops iOS zoom on focus */
  transition: border-color 150ms ease;
}

.input:focus-visible {
  border-color: var(--color-ring);
  outline: 2px solid var(--color-ring);
  outline-offset: 1px;
}

.input[aria-invalid="true"] { border-color: var(--color-destructive); }
```

Labels are always visible above the field (never placeholder-only). Errors show under the field in Arabic, in `#B91C1C`, with `aria-describedby`. Seller, buyer and type pickers are searchable selects.

### Modals and drawers

```css
.modal-overlay { background: rgba(15, 23, 42, 0.5); }   /* no backdrop blur: costly on low-end phones */

.modal {
  background: #FFFFFF;
  border-radius: 12px;
  padding: 24px;
  box-shadow: var(--shadow-lg);
  max-inline-size: 500px;
  inline-size: 90%;
}
```

On phones, forms open full-screen (Mantine `Modal fullScreen` below `sm`); confirm dialogs stay small and centered.

---

## Style Guidelines

**Style:** Minimalism & Swiss Style (`rtl_level: full`: needs no directional rework)

**Keywords:** Clean, simple, functional, high contrast, geometric, sans-serif, grid-based, essential

**Best For:** Enterprise apps, dashboards, professional tools

**Key Effects:** Subtle color transitions (150–200 ms), flat surfaces with a 1px border, clear type hierarchy, fast loading

### Page Pattern

**Pattern Name:** App Shell (Side menu + Filterable Data Table + Detail Panel)

- **Goal:** Internal application workflow: optimize for scan speed and data entry speed on a phone, not for marketing.
- **Action placement:** Toolbar action buttons above the table; on phones the main action is a full-width button at the bottom.
- **Section order:** Side menu (right) or bottom tab bar > Filter & search bar («تصفية» drawer on phones) > Status strip (e.g. review-queue count) > Data table > Detail / edit form

---

## Motion *(override)*

Motion 2/10 means almost none. **No GSAP**: it adds bundle weight against the 300 KB budget and scroll reveals are wrong for a data app (rows must be visible at once).

- Only color, opacity and Mantine's built-in modal/drawer/menu transitions, 150–200 ms, `ease`. Nothing animates width, height or position of content.
- Set Mantine `respectReducedMotion: true`: with `prefers-reduced-motion: reduce`, transitions are off.
- No hover-only information: phones have no hover.

---

## Anti-Patterns (Do NOT Use)

- ❌ Excessive decoration
- ❌ Complex shadows
- ❌ 3D effects
- ❌ Backdrop blur and glass effects
- ❌ Scroll-reveal or entrance animations on tables, cards or forms

### Additional Forbidden Patterns

- ❌ **Emojis as icons**: use Tabler icons
- ❌ **Missing cursor:pointer**: all clickable elements must have `cursor: pointer`
- ❌ **Layout-shifting hovers**: no transforms on hover
- ❌ **Low contrast text**: 4.5:1 minimum for text, 3:1 for control borders and icons
- ❌ **Invisible focus states**: focus must be visible for keyboard use
- ❌ **Physical direction properties**: no `margin-left`, `padding-right`, `left:`, `text-align: left` in component styles
- ❌ **Color as the only signal**: every status has a text label
- ❌ **Fonts or assets from a CDN**: everything ships in the build
- ❌ **Money, stock or prices on Clerk screens**: the server hides them; the UI must not leave empty columns or "0" in their place

---

## Pre-Delivery Checklist

Before delivering any UI code, verify:

- [ ] No emojis used as icons; every icon is from Tabler
- [ ] Directional icons mirrored, non-directional ones not
- [ ] Only logical CSS properties
- [ ] Cairo loads from the repo with the network off (DevTools offline)
- [ ] Numbers in Arabic-Indic digits, numeric columns end-aligned and not wrapping
- [ ] `cursor: pointer` on all clickable elements
- [ ] Every touch target at least 44 × 44 px
- [ ] Text contrast 4.5:1 minimum; control borders 3:1
- [ ] Focus states visible for keyboard navigation
- [ ] `prefers-reduced-motion` respected
- [ ] Responsive: **375, 768, 1024 and 1366 px**
- [ ] No content hidden behind fixed bars; no horizontal page scroll on phones
- [ ] Status chips carry a text label as well as a color

---

## Mantine theme mapping *(added)*

ui-ux-pro-max has no Mantine stack (the React stack search for "mantine" returned no match), so the tokens above are mapped here by hand. Shades follow Mantine's 10-step tuples; `primaryShade` picks the token value. This is the target shape of the theme, for Phase 3 to implement; it is not code that exists yet.

| Token | Mantine setting |
|---|---|
| `--color-primary` `#334155` | `colors.slate[7]` (`slate` = shades below) |
| `--color-accent` `#047857` | `primaryColor: 'stock'`, `primaryShade: 7` |
| `--color-destructive` | `colors.red` (custom tuple below), used as `color="red"` |
| review / override / success | `colors.amber`, `colors.blue`, `colors.violet`, `colors.stock` for `Badge`, `Alert`, `Button` |
| `--color-background` | `body` background via CSS variable `--mantine-color-body` override |
| `--font-*` | `fontFamily`, `headings.fontFamily` |
| `--space-*` | `spacing` |
| radius | `radius`, `defaultRadius: 'md'` |
| breakpoints | `breakpoints` (in em) |
| motion | `respectReducedMotion: true` |
| touch | component `defaultProps` with `size: 'md'` |

```ts
// Target shape only: Phase 3 writes the real file.
import { createTheme, type MantineColorsTuple } from '@mantine/core';

const slate: MantineColorsTuple  = ['#F8FAFC','#F1F5F9','#E2E8F0','#CBD5E1','#94A3B8','#64748B','#475569','#334155','#1E293B','#0F172A'];
const stock: MantineColorsTuple  = ['#ECFDF5','#D1FAE5','#A7F3D0','#6EE7B7','#34D399','#10B981','#059669','#047857','#065F46','#064E3B'];
const amber: MantineColorsTuple  = ['#FFFBEB','#FEF3C7','#FDE68A','#FCD34D','#FBBF24','#F59E0B','#D97706','#B45309','#92400E','#78350F'];
const blue: MantineColorsTuple   = ['#EFF6FF','#DBEAFE','#BFDBFE','#93C5FD','#60A5FA','#3B82F6','#2563EB','#1D4ED8','#1E40AF','#1E3A8A'];
const violet: MantineColorsTuple = ['#F5F3FF','#EDE9FE','#DDD6FE','#C4B5FD','#A78BFA','#8B5CF6','#7C3AED','#6D28D9','#5B21B6','#4C1D95'];
const red: MantineColorsTuple    = ['#FEF2F2','#FEE2E2','#FECACA','#FCA5A5','#F87171','#EF4444','#DC2626','#B91C1C','#991B1B','#7F1D1D'];

export const theme = createTheme({
  fontFamily: 'Cairo, "Segoe UI", Tahoma, Arial, sans-serif',
  headings: { fontFamily: 'Cairo, "Segoe UI", Tahoma, Arial, sans-serif', fontWeight: '700' },
  colors: { slate, stock, amber, blue, violet, red },
  primaryColor: 'stock',
  primaryShade: 7,
  black: '#0F172A',
  defaultRadius: 'md',
  radius: { xs: '2px', sm: '4px', md: '8px', lg: '12px', xl: '16px' },
  spacing: { xs: '4px', sm: '8px', md: '16px', lg: '24px', xl: '32px' },
  breakpoints: { xs: '23.4375em', sm: '48em', md: '64em', lg: '75em', xl: '85.375em' }, // 375, 768, 1024, 1200, 1366
  respectReducedMotion: true,
  cursorType: 'pointer',
  components: {
    Button:     { defaultProps: { size: 'md' } },   // 42px in Mantine: raise to 44px with a min-height in the theme's Button styles
    TextInput:  { defaultProps: { size: 'md' } },
    NumberInput:{ defaultProps: { size: 'md', inputMode: 'decimal' } },
    Select:     { defaultProps: { size: 'md', searchable: true } },
    ActionIcon: { defaultProps: { size: 44 } },
    Modal:      { defaultProps: { radius: 'lg', overlayProps: { backgroundOpacity: 0.5, blur: 0 } } },
  },
});

// Status → Mantine color, for <Badge color=… variant="light">:
// pending / edited: 'amber'  priced: 'blue'  confirmed: 'stock'  override: 'violet'  danger: 'red'  success: 'stock'
```

Check when implementing: Mantine's `light` badge variant computes its own background from the tuple; compare it with the background column of **Semantic status colors** and override with `--badge-bg` if it differs.

---

## Overrides

Changes made by hand to the generated output, at the user's request (**requested**) or to fix a clash with the requested rules or the repo's rules (**follow-on**).

| # | Area | Generated | Now | Why |
|---|---|---|---|---|
| 1 | Font | Poppins (headings) + Open Sans (body), from Google Fonts by `@import` | **Cairo** only, self-hosted woff2 in the repo, no CDN | **Requested.** Offline laptop build; CLAUDE.md forbids CDNs. Poppins and Open Sans have no Arabic glyphs |
| 2 | Stack | React (no Mantine stack in the tool) | Vite + React + TS + **Mantine**, with the **Mantine theme mapping** section | **Requested** |
| 3 | RTL | not covered | `dir="rtl"`, `DirectionProvider`, logical CSS properties only, mirror directional icons | **Requested** |
| 4 | Icons | Heroicons / Lucide | **Tabler** (`@tabler/icons-react`), `IconDotsVertical` for ⋮, no emoji | **Requested** |
| 5 | Numbers | not covered | `Intl.NumberFormat('ar-EG')`, end-aligned tabular columns, no wrap, `<bdi>` in text | **Requested** |
| 6 | Breakpoints | checklist 375 / 768 / 1024 / **1440** | **375 / 768 / 1024 / 1366**, plus 1200 for the fixed side menu from `REWRITE_PLAN.md` | **Requested** (1200 kept from the plan; decided below) |
| 7 | Touch targets | 12px button padding, no minimum | **44 × 44 px** minimum, 8 px gaps | **Requested** |
| 8 | Semantic colors | destructive only | review pending / edited / priced / confirmed, stock override, danger, success, all AA-checked | **Requested** |
| 9 | Dark mode | style "supports" dark | **Light only in Phase 3** (decided below) | **Requested** |
| 10 | Motion | GSAP scroll reveal (300–400 ms) | No GSAP; CSS/Mantine transitions 150–200 ms; reduced motion respected | **Follow-on**: GSAP costs bundle size against the 300 KB budget, and reveals hide table rows |
| 11 | Accent text | `#059669` with **black** text | `#047857` with **white** text (5.48:1) | **Follow-on**: same green family, white text reads better on a button; both pass AA |
| 12 | Input border | `#E2E8F0` (1.2:1 on white) | `#64748B` (4.76:1) | **Follow-on**: WCAG 1.4.11 asks 3:1 for a control's boundary |
| 13 | Hover effects | `translateY` lift on buttons and cards; card `cursor: pointer` | Color change only; cards not clickable by default | **Follow-on**: the file's own "no layout-shifting hovers" rule; phones have no hover |
| 14 | Card background | `#F8FAFC` (same as page) | `#FFFFFF` with 1px border | **Follow-on**: the card was invisible on the page background |
| 15 | Modal overlay | `backdrop-filter: blur(4px)` | No blur | **Follow-on**: blur is slow on low-end phones; style forbids glass effects |
| 16 | Sizes | `padding`, `max-width`, `width` | `min-block-size`, `padding-inline`, `max-inline-size`, `inline-size` | **Follow-on** of #3 |

### Decisions from the Phase 3 grilling (2026-12-16)

1. **Dark mode:** light theme only in Phase 3; dark mode is put off. The tokens files stay light only.
2. **Priced vs confirmed:** no chips for them; chips only for the two awaiting states (see **Semantic status colors**).
3. **Fixed side menu:** starts at `lg` 1200 px; 1366 px stays the laptop test width.
4. **Currency label:** units in column headers and field labels only (see **Numbers**).

### Still open

5. **Tabular figures in Cairo (answered, ticket #37):** Cairo's Arabic-Indic digits are **not** equal width (measured at 32 px: ٠ 8.0, ١ 9.9, ٢ 16.9, ٣ 21.6, ٤ 15.0, ٥ 21.7, ٦ 15.4, ٧ 20.0, ٨ 20.0, ٩ 16.6), and `font-variant-numeric: tabular-nums` changes nothing for them (`frontend/e2e/fonts.spec.ts`). So numeric columns are end-aligned with a fixed number of decimals, which lines up the decimal separator and the last digit but not each digit above the one beneath; do not rely on `tabular-nums` for the Arabic digits.
