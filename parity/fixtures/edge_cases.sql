-- Made-up data that hits the legacy report quirks and the boundaries of every filter.
-- Each block says what it is there to exercise.

INSERT INTO users (id, full_name, username, password_hash, role, created_at, last_login) VALUES
 (1, 'مدير النظام', 'admin', 'scrypt:32768:8:1$fXipBYMAD1Q8rxC5$f840b67309d34f79e38b800f49cafd140ed1c908067b0717deb53bdec1bda1df95cf1340db3b5bedd08b1a73e6f0cd7b77efff0b8d94dad28a4b52999b2cf14a', 'admin', '2026-01-01 08:00:00.000000', NULL);

-- 1 and 3 share a name (quirk c: the type report groups by name).
-- 4 has exits but no entries (quirk a: the overall report drops its exits).
-- 5 is never used.
INSERT INTO potato_type (id, name) VALUES
 (1, 'سبونتا'), (2, 'كارا'), (3, 'سبونتا'), (4, 'ليدي روزيتا'), (5, 'دايموند');

-- 3 has no operations. 4 has a NULL phone.
INSERT INTO seller (id, name, phone) VALUES
 (1, 'بائع أ', '01000000001'), (2, 'بائع ب', '01000000002'), (3, 'بائع ج', '01000000003'), (4, 'بائع د', NULL);

-- 3 never buys.
INSERT INTO buyer (id, name, phone) VALUES
 (1, 'مشتري أ', '01100000001'), (2, 'مشتري ب', NULL), (3, 'مشتري ج', '01100000003');

INSERT INTO entry (id, seller_id, potato_type_id, weight, sacks_count, truck_number, chamber_number, date, notes) VALUES
 -- before any filter range
 (1, 1, 1, 5000.0, 500, 'ن ع 1', 1, '2025-12-31 00:00:00.000000', ''),
 -- first day of January (start-date boundary)
 (2, 1, 1, 2500.5, 250, 'ن ع 2', 1, '2026-01-01 00:00:00.000000', 'ملاحظة فيها "علامات" و ''اقتباس'''),
 -- last day of January, at midnight and at the last second (end-date boundary, end covers the whole day)
 (3, 2, 2, 3000.0, 300, NULL, 2, '2026-01-31 00:00:00.000000', NULL),
 (4, 2, 2, 1000.0, 100, '', 2, '2026-01-31 23:59:59.000000', ''),
 -- first day of February (just outside a January range)
 (5, 1, 2, 1234.56, 123, 'ن ع 3', 1, '2026-02-01 00:00:00.000000', ''),
 -- the second type named سبونتا, in its own chamber
 (6, 4, 3, 800.0, 80, 'ن ع 4', 5, '2026-01-15 00:00:00.000000', ''),
 -- seller 1, type 1, but in chamber 2 (same seller and type, different chamber)
 (7, 1, 1, 600.0, 60, 'ن ع 5', 2, '2026-01-10 00:00:00.000000', '');

INSERT INTO exit (id, buyer_id, seller_id, potato_type_id, weight, price_per_unit, total_price, sacks_count, chamber_number, date, notes) VALUES
 -- ordinary sales of seller 1, type 1, chamber 1
 (1, 1, 1, 1, 1000.0, 10.0, 10000.0, 100, 1, '2026-01-05 00:00:00.000000', ''),
 (2, 2, 1, 1, 333.33, 7.77, 2589.9741, 33, 1, '2026-01-31 00:00:00.000000', 'كسور عشرية'),
 -- oversold: seller 2, type 2, chamber 2 has 4,000 kg in and sells 4,500 kg
 (3, 1, 2, 2, 4500.0, 12.0, 54000.0, 450, 2, '2026-01-20 00:00:00.000000', ''),
 -- type 4 has no entries at all (quirk a); also chamber 7 has no entries
 (4, 2, 4, 4, 200.0, 20.0, 4000.0, 20, 7, '2026-02-10 00:00:00.000000', ''),
 -- the second سبونتا
 (5, 1, 4, 3, 300.0, 9.5, 2850.0, 30, 5, '2026-02-01 00:00:00.000000', ''),
 -- zero sacks, very high price (highest price)
 (6, 2, 1, 2, 100.0, 99.99, 9999.0, 0, 1, '2026-02-15 00:00:00.000000', ''),
 -- very low price (lowest price), at the last second of a day
 (7, 1, 1, 1, 50.0, 0.5, 25.0, 5, 1, '2026-01-31 23:59:59.000000', '');
