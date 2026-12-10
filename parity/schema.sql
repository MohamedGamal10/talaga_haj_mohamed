-- Exact schema of legacy/instance/potato_storage.db (made by db.create_all(), never by Alembic).
-- Every parity fixture starts from this, so the migration test sees the same shape as production.
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL,
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
CREATE TABLE users (
	id INTEGER NOT NULL,
	full_name VARCHAR(100) NOT NULL,
	username VARCHAR(80) NOT NULL,
	password_hash VARCHAR(200) NOT NULL,
	role VARCHAR(20) NOT NULL,
	created_at DATETIME,
	last_login DATETIME,
	PRIMARY KEY (id),
	UNIQUE (username)
);
CREATE TABLE potato_type (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	PRIMARY KEY (id)
);
CREATE TABLE seller (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	phone VARCHAR(20),
	PRIMARY KEY (id)
);
CREATE TABLE buyer (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	phone VARCHAR(20),
	PRIMARY KEY (id)
);
CREATE TABLE entry (
	id INTEGER NOT NULL,
	seller_id INTEGER NOT NULL,
	potato_type_id INTEGER NOT NULL,
	weight FLOAT NOT NULL,
	sacks_count INTEGER NOT NULL,
	truck_number VARCHAR(20),
	chamber_number INTEGER NOT NULL,
	date DATETIME NOT NULL,
	notes TEXT,
	PRIMARY KEY (id),
	FOREIGN KEY(seller_id) REFERENCES seller (id),
	FOREIGN KEY(potato_type_id) REFERENCES potato_type (id)
);
CREATE TABLE exit (
	id INTEGER NOT NULL,
	buyer_id INTEGER NOT NULL,
	seller_id INTEGER NOT NULL,
	potato_type_id INTEGER NOT NULL,
	weight FLOAT NOT NULL,
	price_per_unit FLOAT NOT NULL,
	total_price FLOAT NOT NULL,
	sacks_count INTEGER NOT NULL,
	chamber_number INTEGER NOT NULL,
	date DATETIME NOT NULL,
	notes TEXT,
	PRIMARY KEY (id),
	FOREIGN KEY(buyer_id) REFERENCES buyer (id),
	FOREIGN KEY(seller_id) REFERENCES seller (id),
	FOREIGN KEY(potato_type_id) REFERENCES potato_type (id)
);
