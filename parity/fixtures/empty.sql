-- No data at all: every report must cope with empty tables (no division by zero, empty lists).
INSERT INTO users (id, full_name, username, password_hash, role, created_at, last_login) VALUES
 (1, 'مدير النظام', 'admin', 'scrypt:32768:8:1$fXipBYMAD1Q8rxC5$f840b67309d34f79e38b800f49cafd140ed1c908067b0717deb53bdec1bda1df95cf1340db3b5bedd08b1a73e6f0cd7b77efff0b8d94dad28a4b52999b2cf14a', 'admin', '2026-01-01 08:00:00.000000', NULL);
