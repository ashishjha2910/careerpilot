---
title: SQL and PostgreSQL
summary: Relational data and SQL from basics to joins, aggregation and transactions, plus the PostgreSQL essentials — indexes, EXPLAIN, constraints, roles, backups and avoiding SQL injection.
minutes: 75
match: SQL and PostgreSQL | SQL
---

## Why it matters

Inventories, reports, dashboards and almost every backend sit on a relational database. Infrastructure engineers query them constantly (reports, audits, troubleshooting), and backend engineers design them. PostgreSQL is the most popular open-source choice and what CareerPilot uses.

## Relational basics

- A **table** has **rows** (records) and **columns** (typed fields).
- A **primary key** uniquely identifies each row; a **foreign key** references a row in another table.
- **Normalisation** stores each fact once (domains in one table, DNS records in another, linked by `domain_id`) to avoid inconsistent copies.

```text
 domains                         dns_records
 ┌────┬──────────────────┬──────────┐   ┌────┬───────────┬───────┬──────────────────────────┐
 │ id │ name             │ team     │   │ id │ domain_id │ type  │ value                    │
 ├────┼──────────────────┼──────────┤   ├────┼───────────┼───────┼──────────────────────────┤
 │ 1  │ shop.example.com │ commerce │◄──│ 10 │ 1         │ CNAME │ shop.example.com.cdn.net │
 │ 2  │ blog.example.com │ content  │◄──│ 11 │ 2         │ A     │ 203.0.113.10             │
 └────┴──────────────────┴──────────┘   └────┴───────────┴───────┴──────────────────────────┘
```

## Creating tables with constraints

```sql
CREATE TABLE domains (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    team        text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dns_records (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    domain_id  bigint NOT NULL REFERENCES domains(id) ON DELETE CASCADE,
    type       text NOT NULL CHECK (type IN ('A', 'AAAA', 'CNAME', 'TXT', 'MX', 'CAA')),
    value      text NOT NULL,
    ttl        integer NOT NULL DEFAULT 300 CHECK (ttl BETWEEN 30 AND 86400)
);
```

Constraints (`NOT NULL`, `UNIQUE`, `CHECK`, foreign keys) make bad data impossible rather than relying on application code. Use `timestamptz` for times.

## Querying

```sql
SELECT name, team FROM domains WHERE team = 'commerce' ORDER BY name LIMIT 20;

-- JOIN: each record with its domain name
SELECT d.name, r.type, r.value
FROM dns_records r
JOIN domains d ON d.id = r.domain_id
WHERE r.type = 'CNAME';

-- LEFT JOIN: domains with NO records (missing data)
SELECT d.name FROM domains d
LEFT JOIN dns_records r ON r.domain_id = d.id
WHERE r.id IS NULL;

-- Aggregation
SELECT d.team, count(*) AS records, count(*) FILTER (WHERE r.type = 'CNAME') AS cnames
FROM dns_records r JOIN domains d ON d.id = r.domain_id
GROUP BY d.team
HAVING count(*) > 10
ORDER BY records DESC;
```

| Join | Returns |
| --- | --- |
| `INNER JOIN` | Only rows with a match in both tables |
| `LEFT JOIN` | All rows from the left table, matched rows or NULLs from the right |
| `FULL JOIN` | All rows from both, NULLs where no match |

Order of evaluation to remember: `FROM/JOIN → WHERE → GROUP BY → HAVING → SELECT → ORDER BY → LIMIT`. `WHERE` filters rows before grouping; `HAVING` filters groups.

## Changing data and transactions

```sql
BEGIN;
UPDATE dns_records SET ttl = 60 WHERE domain_id = 1;
INSERT INTO domains (name, team) VALUES ('api.example.com', 'platform');
COMMIT;            -- or ROLLBACK; to undo everything since BEGIN
```

Transactions are **ACID**: Atomic (all or nothing), Consistent (constraints hold), Isolated (concurrent transactions don't see each other's half-done work), Durable (committed data survives crashes). Always run a `SELECT` with the same `WHERE` before an `UPDATE`/`DELETE`, and do risky changes inside `BEGIN` so you can `ROLLBACK`.

## Performance: indexes and EXPLAIN

An **index** lets the database find rows without scanning the whole table — like a book's index.

```sql
CREATE INDEX ix_dns_records_domain_id ON dns_records (domain_id);   -- foreign keys are not indexed automatically
EXPLAIN ANALYZE SELECT * FROM dns_records WHERE domain_id = 1;      -- "Index Scan" good, "Seq Scan" on big tables = check
```

Indexes speed up reads but slow writes and use space; add them for columns you filter, join or sort on frequently.

## Security: SQL injection

Never build SQL by joining strings with user input:

```python
# VULNERABLE: name = "x' OR '1'='1" returns everything; worse payloads modify data
cur.execute(f"SELECT * FROM domains WHERE name = '{name}'")

# SAFE: parameters are sent separately and never interpreted as SQL
cur.execute("SELECT * FROM domains WHERE name = %s", (name,))
```

Also: give applications a **least-privilege role** (no superuser, only needed tables), don't expose port 5432 to the internet, require TLS for remote connections, and keep credentials out of code.

## Operations essentials

- **Backups**: `pg_dump -Fc dbname > db.dump` for logical backups; restore with `pg_restore`. Test restores regularly — an untested backup isn't a backup. Production uses point-in-time recovery or managed services (AWS RDS).
- **Connections**: each connection costs memory; use a connection pool.
- **Migrations**: schema changes in versioned files (Alembic for Python) applied the same way everywhere.

## Commands to try

```bash
docker run -d --name pg -e POSTGRES_PASSWORD=lab -p 127.0.0.1:5432:5432 postgres:16-alpine
sleep 3
docker exec -it pg psql -U postgres
```

Inside `psql`, paste the `CREATE TABLE` statements above, then:

```sql
INSERT INTO domains (name, team) VALUES ('shop.example.com','commerce'), ('blog.example.com','content'), ('old.example.com','content');
INSERT INTO dns_records (domain_id, type, value) VALUES (1,'CNAME','shop.example.com.cdn.net'), (2,'A','203.0.113.10');
\dt                       -- list tables
\d dns_records            -- describe a table
-- now run the JOIN, LEFT JOIN and GROUP BY queries above
INSERT INTO dns_records (domain_id, type, value) VALUES (1,'BOGUS','x');   -- rejected by the CHECK constraint
\q
```

Clean up with `docker rm -f pg`.

## Common mistakes

- `UPDATE` or `DELETE` without a `WHERE` (or with the wrong one), outside a transaction.
- String-built queries (SQL injection).
- Missing indexes on foreign keys and frequent filters.
- Storing times without time zones; storing comma-separated lists in one column.
- Applications connecting as the superuser.

## Self-check quiz

**Q1. What's the difference between `WHERE` and `HAVING`?**

> **Answer:** `WHERE` filters individual rows before grouping; `HAVING` filters groups after `GROUP BY` and can use aggregates such as `count(*)`.

**Q2. Which join finds domains that have no DNS records?**

> **Answer:** A `LEFT JOIN` from domains to dns_records with `WHERE dns_records.id IS NULL`.

**Q3. What does a transaction guarantee?**

> **Answer:** ACID: all statements succeed or none do (atomic), constraints stay valid (consistent), concurrent transactions don't see partial work (isolated), and committed changes survive crashes (durable).

**Q4. How do you prevent SQL injection in Python?**

> **Answer:** Use parameterised queries (placeholders with values passed separately) or a safe ORM, never string formatting with user input, plus least-privilege database roles.

**Q5. `EXPLAIN ANALYZE` shows a Seq Scan on a 10-million-row table for a query filtering by `domain_id`. What do you do?**

> **Answer:** Add an index on `domain_id` (if the filter is selective and frequent), then re-run `EXPLAIN ANALYZE` to confirm an index scan and faster execution.

## Interview questions

**Explain the different types of SQL joins.**

> **Answer:** INNER JOIN returns rows that match in both tables. LEFT JOIN returns all rows from the left table with matching right rows or NULLs. RIGHT JOIN is the mirror image. FULL OUTER JOIN returns all rows from both, with NULLs where there's no match. CROSS JOIN returns every combination.

**A query that used to be fast is now slow. How do you investigate?**

> **Answer:** Run `EXPLAIN ANALYZE` to see the plan and where time goes, looking for sequential scans on large tables, bad row estimates or expensive sorts. Check whether data volume grew, indexes are missing or unused, statistics are stale (run ANALYZE), or locks and other queries are contending (`pg_stat_activity`). Fix with an index, query rewrite, updated statistics or pagination, and verify the improvement.

**What is an index and what are its trade-offs?**

> **Answer:** A separate data structure (usually a B-tree) that lets the database find rows by column values without scanning the whole table. It makes reads with matching filters, joins and sorts much faster, but uses disk space and slows inserts, updates and deletes, so add indexes for real query patterns only.

**How would you back up and restore a PostgreSQL database?**

> **Answer:** For logical backups, `pg_dump -Fc` on a schedule, stored off the server, encrypted and retained per policy, restored with `pg_restore`. For production, continuous WAL archiving for point-in-time recovery or managed snapshots (such as RDS automated backups). Most importantly, test restores regularly and monitor backup jobs.
