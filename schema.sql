CREATE TABLE IF NOT EXISTS customers (
 batch uuid, id integer, name text NOT NULL, do_not_call boolean DEFAULT false,
 PRIMARY KEY (batch,id)
);
CREATE TABLE IF NOT EXISTS technicians (
 batch uuid, id integer, name text NOT NULL, PRIMARY KEY (batch,id)
);
CREATE TABLE IF NOT EXISTS visits (
 batch uuid, customer integer, day date NOT NULL, original_tech integer, original_slot text,
 PRIMARY KEY (batch,customer), FOREIGN KEY(batch,customer) REFERENCES customers,
 FOREIGN KEY(batch,original_tech) REFERENCES technicians
);
CREATE TABLE IF NOT EXISTS waiting_list (
 batch uuid, customer integer, position integer, available text, promoted boolean DEFAULT false,
 PRIMARY KEY(batch,customer), UNIQUE(batch,position), FOREIGN KEY(batch,customer) REFERENCES customers
);
CREATE TABLE IF NOT EXISTS call_responses (
 batch uuid, customer integer, response text NOT NULL, reply text NOT NULL,
 PRIMARY KEY(batch,customer), FOREIGN KEY(batch,customer) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS schedule (
 batch uuid, customer integer, tech integer NOT NULL, slot text NOT NULL,
 status text NOT NULL CHECK(status IN ('held','confirmed','standby')),
 PRIMARY KEY(batch,customer), UNIQUE(batch,tech,slot),
 FOREIGN KEY(batch,customer) REFERENCES visits, FOREIGN KEY(batch,tech) REFERENCES technicians
);
CREATE TABLE IF NOT EXISTS decisions (
 batch uuid, customer integer, action text NOT NULL, reason text NOT NULL,
 PRIMARY KEY(batch,customer), FOREIGN KEY(batch,customer) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS outbox (
 batch uuid, customer integer, document jsonb NOT NULL, delivered boolean DEFAULT false,
 PRIMARY KEY(batch,customer)
);
