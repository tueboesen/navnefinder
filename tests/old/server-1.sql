BEGIN TRANSACTION;
CREATE TABLE groups(
  code TEXT PRIMARY KEY, gender TEXT NOT NULL, created INTEGER NOT NULL,
  reveal TEXT NOT NULL DEFAULT 'after');
INSERT INTO "groups" VALUES('BX9PY6PP','boy',1798270676,'always');
CREATE TABLE history(
  id INTEGER PRIMARY KEY,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  name TEXT NOT NULL, vote TEXT, at INTEGER NOT NULL);
INSERT INTO "history" VALUES(1,1,'Bo','yes',1798270676);
INSERT INTO "history" VALUES(2,1,'Bo',NULL,1798270676);
INSERT INTO "history" VALUES(3,1,'Bo','maybe',1798270676);
INSERT INTO "history" VALUES(4,2,'Bo','yes',1798270676);
INSERT INTO "history" VALUES(5,2,'Gone','yes',1798270676);
CREATE TABLE members(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  nickname TEXT NOT NULL, filters TEXT NOT NULL DEFAULT '{}', created INTEGER NOT NULL);
INSERT INTO "members" VALUES(1,'BX9PY6PP','Ann','{"order": "popular", "period": "ten", "standard": ["rare"], "own": [{"type": "group", "on": true, "not": false, "name": "K", "join": "all", "rules": [{"type": "starts", "on": true, "not": false, "text": "k"}]}]}',1798270676);
INSERT INTO "members" VALUES(2,'BX9PY6PP','Ben','{}',1798270676);
CREATE TABLE sessions(
  token_hash TEXT PRIMARY KEY,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE);
INSERT INTO "sessions" VALUES('9bdf10a691a1cfda89d9ff66629d1609ab176cec9b6a3146a8929f28937a9fce',1);
CREATE TABLE votes(
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  name TEXT NOT NULL, vote TEXT NOT NULL, at INTEGER NOT NULL,
  PRIMARY KEY(member_id, name)) WITHOUT ROWID;
INSERT INTO "votes" VALUES(1,'Bo','maybe',1798270676);
INSERT INTO "votes" VALUES(2,'Bo','yes',1798270676);
INSERT INTO "votes" VALUES(2,'Gone','yes',1798270676);
CREATE INDEX members_group ON members(group_code);
CREATE INDEX history_name ON history(member_id, name);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('members',2);
COMMIT;
