# Database (SQLite)

Owner: tech lead (Stewart). The exact table definitions are in [`core/schema.sql`](../core/schema.sql);
this page explains them. The database file is `data/wastewise.db`, created on first start. It is not committed.

Why SQLite: one file, nothing to install, runs on one laptop, and is plenty for a few hundred reports a month.
To look inside, use [DB Browser for SQLite](https://sqlitebrowser.org/) (free) or the JSON API (`/api/cases`).

```
landmarks 1───* cases *───1 reporters        (reporter = anonymous hash, no phone number)
                  │ 1
                  ├──* photos                (before / after, in data/photos/)
                  ├──* case_events           (the timeline on the case page)
                  ├──* notifications         (WhatsApp alerts and closing messages)
                  └──* cases (duplicate_of)  (duplicate reports point at the first case)
```

## landmarks

The places residents pick by number. Loaded from `seed/landmarks.csv` every time the app starts.

| Column | Meaning |
| --- | --- |
| id | internal id |
| number | the number residents reply with (unique) |
| name | e.g. Playground |
| lat, lng | map position |
| owner | `JMB/MC` (strata) or `MBPJ` (council): who cleans it |
| near_drain | 1 = next to a drain (adds to the health risk score) |
| active | 0 = removed from the CSV; hidden but kept for old cases |

## reporters

One row per WhatsApp number that has used the bot, **without the number**.

| Column | Meaning |
| --- | --- |
| reporter_hash | HMAC-SHA256 of the number with `PHONE_HASH_SALT` (64 hex characters) |
| language | `en`, `ms`, `zh` or `ta`, chosen in the first conversation |
| first_seen, last_seen | times |

## cases

One row per report. Duplicate reports are rows too, linked with `duplicate_of`.

| Column | Meaning |
| --- | --- |
| id, ref | `ref` is what people see: `WW-0007` |
| created_at | when it was reported (local time, `YYYY-MM-DDTHH:MM:SS`) |
| source | `whatsapp`, `fake` (fake WhatsApp page), `assisted` (form) or `seed` (demo data) |
| reporter_hash | who reported it (NULL for assisted reports) |
| language | the reporter's language at the time |
| landmark_id | where |
| description | assisted reports only |
| ai_tag, ai_confidence, ai_reason, ai_model | Gemini's answer. `ai_tag` NULL = not tagged yet, `error` = tagging failed |
| size, standing_water | from Gemini, used by the risk score |
| needs_review | 1 = Gemini was unsure (confidence < 0.6) or failed |
| tagged_at | when the tag arrived |
| final_tag | the label set by the JMB/MC; **wins over ai_tag** everywhere |
| risk_score, risk_level, risk_reasons | from `ai_evaluation/risk.py`; reasons is a JSON list shown on the case page |
| status | `New`, `Assigned`, `Escalated`, `Returned` or `Resolved` |
| assigned_to | a team, e.g. "Cleaning contractor" (not a person's name) |
| escalation_note | note for MBPJ |
| duplicate_of, duplicate_reason | set by the duplicate rule |
| returned, previous_case_id | set by the returned rule (came back within 14 days of `previous_case_id`'s cleanup) |
| processed_at | when the rules ran (they run once per case) |
| resolved_at | when it was closed |

The "waste type" shown everywhere is `final_tag` if set, otherwise `ai_tag` (unless it is `error`).

## photos

| Column | Meaning |
| --- | --- |
| case_id | the case |
| kind | `before` (the report) or `after` (the cleaned spot) |
| file_name | file in `data/photos/`, e.g. `WW-0007_before_a1b2c3.jpg` |
| sha256 | finds the exact same photo sent twice (duplicate rule 1) |
| created_at | time |

## case_events

The timeline on the case page. `action` is one of: `reported`, `tagged`, `duplicate`, `returned`, `scored`,
`hotspot`, `assigned`, `escalated`, `relabelled`, `resolved`, `notified`. `detail` is the sentence shown.

## notifications

Every WhatsApp message the system sends on its own.

| Column | Meaning |
| --- | --- |
| recipient_hash | hashed number (residents and JMB/MC alike) |
| recipient_role | `resident` or `jmb` |
| kind | `new_case`, `hotspot` or `closing` |
| case_id, landmark_id | what it was about |
| body | the message text |
| status | `queued` → `sent` / `failed`; `demo` = fake number (shown on the fake WhatsApp page); `pending` = resident not reachable now, `delivered_on_reply` = added to the bot's next reply |
| error, sent_at | delivery details |

## Changing the schema

1. Tell the tech lead first: every module depends on it.
2. Add the column in `core/schema.sql` **and** bump `SCHEMA_VERSION` in `core/db.py`.
3. `CREATE TABLE IF NOT EXISTS` doesn't add columns to an existing database: for the prototype, delete
   `data/` and run `python -m core.seed --demo` again.
4. Run `python -m pytest`.
