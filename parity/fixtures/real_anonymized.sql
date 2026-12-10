-- The production data as of 2026-12-10, with personal data replaced.
-- Weights, sacks, prices, chambers, dates and ids are unchanged, so stock and sales match production:
-- stock 3,600 kg سبونتا and 900 kg كارا.
-- Users are test-only: admin / parity-admin (role admin) and clerk / parity-viewer (role viewer).

INSERT INTO users (id, full_name, username, password_hash, role, created_at, last_login) VALUES
 (1, 'مدير النظام', 'admin', 'scrypt:32768:8:1$fXipBYMAD1Q8rxC5$f840b67309d34f79e38b800f49cafd140ed1c908067b0717deb53bdec1bda1df95cf1340db3b5bedd08b1a73e6f0cd7b77efff0b8d94dad28a4b52999b2cf14a', 'admin', '2025-05-12 18:50:23.407915', '2026-08-16 16:48:28.496678'),
 (2, 'مدخل تجريبي', 'clerk', 'scrypt:32768:8:1$7tNmISHAyTLWsBFT$c3dd93667edfa37c178a6a2cc1a50cab1b1179c6680fbecb2778e63c0113993c89bc00e8c18a601a6cba09e54bf26ba64735b525c202118f8360fe8a3621d5d4', 'viewer', '2025-05-12 18:53:54.331092', '2025-05-12 18:56:58.419675');

INSERT INTO potato_type (id, name) VALUES (1, 'سبونتا'), (2, 'كارا');

INSERT INTO seller (id, name, phone) VALUES (1, 'بائع أ', '01000000001'), (2, 'بائع ب', '01000000002');

INSERT INTO buyer (id, name, phone) VALUES (1, 'مشتري أ', '01100000001'), (2, 'مشتري ب', '01100000002');

INSERT INTO entry (id, seller_id, potato_type_id, weight, sacks_count, truck_number, chamber_number, date, notes) VALUES
 (1, 1, 1, 1000.0, 100, 'ن ع 1', 1, '2025-05-12 00:00:00.000000', ''),
 (2, 2, 2, 1000.0, 103, 'ن ع 1', 3, '2025-05-12 00:00:00.000000', ''),
 (3, 1, 1, 1000.0, 110, '1', 1, '2025-05-13 00:00:00.000000', ''),
 (4, 1, 1, 1000.0, 200, '1', 1, '2025-05-13 00:00:00.000000', ''),
 (5, 1, 1, 1000.0, 100, 'ن ع 2', 1, '2025-05-16 00:00:00.000000', ''),
 (6, 1, 1, 1000.0, 100, 'ن ع 1', 1, '2025-05-16 00:00:00.000000', ''),
 (7, 1, 1, 1000.0, 100, 'ن ع 2', 1, '2025-05-17 00:00:00.000000', ''),
 (8, 1, 2, 1000.0, 50, 'ن ع 1', 1, '2025-07-04 00:00:00.000000', '');

INSERT INTO exit (id, buyer_id, seller_id, potato_type_id, weight, price_per_unit, total_price, sacks_count, chamber_number, date, notes) VALUES
 (1, 1, 1, 1, 500.0, 10.0, 5000.0, 50, 1, '2025-05-12 00:00:00.000000', ''),
 (2, 1, 1, 1, 400.0, 15.0, 6000.0, 40, 1, '2025-05-13 00:00:00.000000', ''),
 (3, 1, 1, 1, 500.0, 14.5, 7250.0, 50, 1, '2025-05-16 00:00:00.000000', ''),
 (4, 1, 1, 1, 500.0, 14.5, 7250.0, 50, 1, '2025-05-16 00:00:00.000000', ''),
 (5, 1, 1, 1, 500.0, 16.0, 8000.0, 500, 1, '2025-05-17 00:00:00.000000', ''),
 (6, 1, 1, 2, 1000.0, 12.5, 12500.0, 50, 1, '2025-07-04 00:00:00.000000', ''),
 (7, 1, 2, 2, 50.0, 24.0, 1200.0, 50, 3, '2026-08-16 00:00:00.000000', ''),
 (8, 2, 2, 2, 50.0, 30.0, 1500.0, 50, 3, '2026-08-16 00:00:00.000000', '');
