# Alomda cold store (ثلاجة الحاج محمد حميدة)

A potato cold store: **Sellers** keep potatoes in numbered **Chambers**, and the stock is later sold to **Buyers**.

## Parties

**Seller** (البائع):
The farmer or owner whose potatoes are stored in the cold store and whose stock is sold. Two Sellers may share a name: they are different people.
_Avoid_: Farmer, owner, client

**Buyer** (المشتري):
The person who buys a **Seller**'s potatoes in an **Exit**. Two Buyers may share a name.
_Avoid_: Customer, trader

## Goods

**Potato type** (نوع البطاطس):
A variety of potato, such as سبونتا or كارا. Each Potato type has its own name: two spellings of the same Arabic name (أ/ا, ة/ه, ى/ي, tatweel, diacritics, spaces) are the same name.
_Avoid_: Kind, product

**Chamber** (العنبر):
A numbered storage room in the cold store.
_Avoid_: Room, store, warehouse

**Entry** (دخول):
Potatoes of one **Seller** and **Potato type** coming into a **Chamber**, recorded by weight and sacks. An Entry has no price.
_Avoid_: Receipt, inbound, deposit

**Exit** (خروج):
A sale of a **Seller**'s potatoes from a **Chamber** to a **Buyer**, recorded by weight and sacks, with a price per kg.
_Avoid_: Sale, outbound, withdrawal

**Exit awaiting review** (خروج بانتظار المراجعة):
An **Exit** recorded or changed by a **Data entry clerk** that an **Accountant** has not yet priced or confirmed.
_Avoid_: Draft, pending sale, incomplete entry, unpriced exit

**Review queue** (عمليات تحتاج مراجعة):
The **Accountant**'s list of every **Exit awaiting review**. An **Exit** leaves it once the **Accountant** prices or confirms it, and returns to it if a **Data entry clerk** changes it again.
_Avoid_: Notifications, inbox, to-do list

**Stock** (المخزون / المتبقي):
What is left in the cold store: the weight and sacks of all **Entries** minus those of all **Exits**, for a given **Seller**, **Potato type** and **Chamber**.
_Avoid_: Inventory, balance

**Stock override** (تجاوز المخزون):
An **Admin**'s confirmed decision to save an **Exit**, or a change to an **Entry**, that leaves the **Stock** below zero by weight. Only the **Admin** can make one, and each one is recorded.
_Avoid_: Force, bypass, oversell

## People who use the app

**Admin** (مدير النظام):
A user who can do everything in the app, with no restriction.
_Avoid_: Superuser, owner

**Data entry clerk** (مدخل بيانات):
A user who records **Entries** and **Exits** with quantities and notes only, and never sees prices or any calculated figures.
_Avoid_: Viewer, operator

**Accountant** (محاسب):
A user who works through the **Review queue**, pricing and confirming each **Exit awaiting review**, and who can see and correct all **Entries** and **Exits**. An Accountant cannot delete **Entries** or **Exits**, but can delete a **Seller**, **Buyer** or **Potato type** that nothing uses.
_Avoid_: Reviewer, cashier

**Deactivated user** (مستخدم موقوف):
A user the **Admin** has stopped from signing in, whose records and history stay in the app. The **Admin** can reactivate them.
_Avoid_: Disabled, banned, deleted user, blocked

**Session** (جلسة):
One signed-in device of a user, from sign-in until sign-out or expiry. Signing out ends only that device's Session; deactivating the user or changing their password ends all of them.
_Avoid_: Login, token, cookie
