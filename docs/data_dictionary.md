# Final database dictionary

Generated from PRAGMA table_info and foreign_key_list of the delivered schema.

## app_user

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| user_id | INTEGER | 0 | 1 | None |
| name | TEXT | 1 | 0 | None |
| role | TEXT | 1 | 0 | None |

Foreign keys: []

## category

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| category_id | INTEGER | 0 | 1 | None |
| name | TEXT | 1 | 0 | None |
| parent_id | INTEGER | 0 | 0 | None |

Foreign keys: [(0, 0, 'category', 'parent_id', 'category_id', 'NO ACTION', 'NO ACTION', 'NONE')]

## claim

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| claim_id | INTEGER | 0 | 1 | None |
| match_id | INTEGER | 1 | 0 | None |
| applicant_id | INTEGER | 1 | 0 | None |
| evidence | TEXT | 1 | 0 | None |
| status | TEXT | 1 | 0 | 'pending' |
| reviewed_by | INTEGER | 0 | 0 | None |
| review_note | TEXT | 0 | 0 | None |
| created_at | TEXT | 1 | 0 | None |
| reviewed_at | TEXT | 0 | 0 | None |

Foreign keys: [(0, 0, 'app_user', 'reviewed_by', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE'), (1, 0, 'app_user', 'applicant_id', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE'), (2, 0, 'match_record', 'match_id', 'match_id', 'NO ACTION', 'NO ACTION', 'NONE')]

## credential

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| user_id | INTEGER | 0 | 1 | None |
| username | TEXT | 1 | 0 | None |
| password_hash | TEXT | 1 | 0 | None |

Foreign keys: [(0, 0, 'app_user', 'user_id', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE')]

## item

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| item_id | INTEGER | 0 | 1 | None |
| item_type | TEXT | 1 | 0 | None |
| category_id | INTEGER | 1 | 0 | None |
| location_id | INTEGER | 1 | 0 | None |
| event_date | TEXT | 1 | 0 | None |
| color | TEXT | 0 | 0 | None |
| title | TEXT | 1 | 0 | None |
| description | TEXT | 0 | 0 | None |
| keywords | TEXT | 0 | 0 | None |
| status | TEXT | 1 | 0 | 'open' |
| reporter_id | INTEGER | 0 | 0 | None |
| contact | TEXT | 0 | 0 | None |
| created_at | TEXT | 1 | 0 | None |
| updated_at | TEXT | 1 | 0 | None |

Foreign keys: [(0, 0, 'app_user', 'reporter_id', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE'), (1, 0, 'location', 'location_id', 'location_id', 'NO ACTION', 'NO ACTION', 'NONE'), (2, 0, 'category', 'category_id', 'category_id', 'NO ACTION', 'NO ACTION', 'NONE')]

## item_status_log

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| log_id | INTEGER | 0 | 1 | None |
| item_id | INTEGER | 1 | 0 | None |
| from_status | TEXT | 1 | 0 | None |
| to_status | TEXT | 1 | 0 | None |
| match_id | INTEGER | 0 | 0 | None |
| operator_id | INTEGER | 0 | 0 | None |
| note | TEXT | 0 | 0 | None |
| created_at | TEXT | 1 | 0 | None |

Foreign keys: [(0, 0, 'app_user', 'operator_id', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE'), (1, 0, 'match_record', 'match_id', 'match_id', 'NO ACTION', 'NO ACTION', 'NONE'), (2, 0, 'item', 'item_id', 'item_id', 'NO ACTION', 'NO ACTION', 'NONE')]

## location

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| location_id | INTEGER | 0 | 1 | None |
| name | TEXT | 1 | 0 | None |
| building | TEXT | 1 | 0 | None |
| zone | TEXT | 1 | 0 | None |
| floor | INTEGER | 0 | 0 | None |

Foreign keys: []

## match_record

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| match_id | INTEGER | 0 | 1 | None |
| lost_item_id | INTEGER | 1 | 0 | None |
| found_item_id | INTEGER | 1 | 0 | None |
| c_score | REAL | 1 | 0 | None |
| p_score | REAL | 1 | 0 | None |
| t_score | REAL | 1 | 0 | None |
| color_score | REAL | 0 | 0 | None |
| desc_score | REAL | 1 | 0 | None |
| total_score | REAL | 1 | 0 | None |
| band | TEXT | 1 | 0 | None |
| status | TEXT | 1 | 0 | 'candidate' |
| created_at | TEXT | 1 | 0 | None |
| decided_by | INTEGER | 0 | 0 | None |
| active | INTEGER | 1 | 0 | 1 |

Foreign keys: [(0, 0, 'app_user', 'decided_by', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE'), (1, 0, 'item', 'found_item_id', 'item_id', 'NO ACTION', 'NO ACTION', 'NONE'), (2, 0, 'item', 'lost_item_id', 'item_id', 'NO ACTION', 'NO ACTION', 'NONE')]

## matching_config

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| key | TEXT | 0 | 1 | None |
| value | TEXT | 1 | 0 | None |
| remark | TEXT | 0 | 0 | None |

Foreign keys: []

## session

| Column | Type | Not null | Primary key | Default |
|---|---|---|---|---|
| token | TEXT | 0 | 1 | None |
| user_id | INTEGER | 1 | 0 | None |
| csrf | TEXT | 1 | 0 | None |
| expires | REAL | 1 | 0 | None |

Foreign keys: [(0, 0, 'app_user', 'user_id', 'user_id', 'NO ACTION', 'NO ACTION', 'NONE')]
