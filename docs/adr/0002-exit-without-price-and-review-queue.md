# An exit can exist without a price, and goes through a review queue

In the legacy app every exit has a price, because the same person records it. Now a **Data entry clerk** records an exit's quantities without a price, and it waits in the **Accountant**'s **Review queue** until it is priced or confirmed. So `price_per_unit` and `total_price` may be empty, and each exit has a review status. Entries have no price and no review step.

## Rules

- An exit recorded by a clerk starts as awaiting review. One recorded by an Accountant or Admin, with its price, is reviewed from the start.
- If a clerk edits one of their own exits after it has been priced, it goes back into the queue marked as edited. The price per kg is kept and the total is recalculated, and the Accountant sees the old and new values. A clerk can delete their own exit only before its first price; after that, only the Admin can delete it.
- An exit awaiting review reduces stock straight away, because the goods have left. It is left out of sales totals and the average, highest and lowest price, and reports say how many exits are waiting. A buyer invoice cannot be printed for it.
- The Accountant fixes mistakes directly; there is no way to send an exit back to the clerk. The audit log records each change.
- The queue is in the app only: a bell with a count, a list page and a home-screen card, refreshed about every 30 seconds. Exits recorded offline join the queue when they are synced.

## Considered Options

- **Every record (entries too) needs review.** Rejected by the owner: only the price is missing, and entries have none.
- **Clear the price when a clerk edits a priced exit.** Rejected: a weight correction rarely changes the agreed price per kg, so the Accountant confirms it instead of entering it again.
