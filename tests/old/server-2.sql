BEGIN TRANSACTION;
CREATE TABLE groups(
  code TEXT PRIMARY KEY, owner INTEGER, settings TEXT NOT NULL,
  created INTEGER NOT NULL, used INTEGER NOT NULL);
INSERT INTO "groups" VALUES('BX9PY6PP',1,'{"gender":["boy",1798814607000],"reveal":["after",1798814607000],"filters":[{"standard":["rare"],"own":[]},1700000000000]}',1798814607,1798814607);
CREATE TABLE log(
  rev INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
  id TEXT NOT NULL, name TEXT NOT NULL, vote TEXT, at INTEGER NOT NULL,
  UNIQUE(member_id, id));
INSERT INTO "log" VALUES(1,'BX9PY6PP',1,'ann-answer-1','Oscar','yes',1700000000000);
INSERT INTO "log" VALUES(2,'BX9PY6PP',1,'ann-answer-2','Bo','no',1700000000001);
INSERT INTO "log" VALUES(3,'BX9PY6PP',1,'ann-answer-3','Bo',NULL,1700000000002);
INSERT INTO "log" VALUES(4,'BX9PY6PP',2,'ben-answer-1','Oscar','maybe',1700000000003);
INSERT INTO "log" VALUES(5,'BX9PY6PP',3,'cat-answer-1','Aksel','no',1700000000004);
CREATE TABLE members(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  group_code TEXT NOT NULL REFERENCES groups(code) ON DELETE CASCADE,
  nickname TEXT NOT NULL, settings TEXT NOT NULL DEFAULT '{}', created INTEGER NOT NULL);
INSERT INTO "members" VALUES(1,'BX9PY6PP','Ann','{"order":["popular",1700000000000]}',1798814607);
INSERT INTO "members" VALUES(2,'BX9PY6PP','Ben','{}',1798814607);
INSERT INTO "members" VALUES(3,'BX9PY6PP','Cat','{}',1798814607);
CREATE TABLE sessions(
  token_hash TEXT PRIMARY KEY,
  member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE);
INSERT INTO "sessions" VALUES('dfa603dfa2ef13eb23a30434d7feef5de20829cb6c5181623c8028a74eaf4971',1);
INSERT INTO "sessions" VALUES('096835dcf70a20417cf2111f4634cbb41be9a56a0e9be1a68a597d92e460e3c0',2);
INSERT INTO "sessions" VALUES('36356ff9972804605c91cedcc093dcd87696be5a13746c3e8a3fd2ddbec8838c',3);
CREATE INDEX members_group ON members(group_code);
CREATE INDEX sessions_member ON sessions(member_id);
CREATE INDEX log_group ON log(group_code, rev);
CREATE INDEX log_name ON log(member_id, name);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('members',3);
INSERT INTO "sqlite_sequence" VALUES('log',5);
PRAGMA user_version = 1;
COMMIT;
