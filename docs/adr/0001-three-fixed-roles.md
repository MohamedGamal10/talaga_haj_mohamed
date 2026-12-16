# Three fixed roles instead of a role editor

The app has exactly three roles, defined in code: **Admin** (مدير النظام) can do everything, **Accountant** (محاسب) sees and corrects everything and prices exits but cannot delete Entries or Exits or manage users (clarified 2026-12-16: it can delete a Seller, Buyer or Potato type that no Entry or Exit uses), and **Data entry clerk** (مدخل بيانات) records quantities and notes only and never sees prices, totals, stock or reports. We first proposed admin-editable roles with per-action and per-field-group permissions, but the store has one real workflow (the clerk records, the accountant prices) and the owner wants it fixed and simple. The legacy `viewer` role becomes Data entry clerk on migration.

## Considered Options

- **Admin-defined roles with permission checkboxes** (per record type × view/add/edit/delete, plus "see money", "see contacts", per-report access). Rejected: more screens, more ways to misconfigure, and no second workflow that needs it. The permission check still lives in one server-side dependency, so adding a fourth role, or limiting a user to certain sellers or chambers, stays a contained change.

## Consequences

- Hiding is done by the server: responses for a Data entry clerk never contain price, total, stock or report fields, and a stock-check error tells the clerk the exit is too large without giving the stock figure.
- Every entry and exit records who created it, because the clerk's edit and delete rights depend on ownership.
