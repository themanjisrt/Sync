# Data entry guide

One decree = one row in `petitioners`, plus rows in the other tables, all with the **same `decree_id`**.
Leave the ID columns other than `decree_id` blank. They are auto-numbered.

| Table | Rows per decree | You fill in |
|---|---|---|
| `petitioners` | exactly 1 | `decree_id`, `petitioner_name`, `petitioner_title`, `petitioner_gender` (`male` / `female` / `group`), `complaint_subject`, `month`, `year` |
| `locations` | 1 or more (one per place) | `decree_id`, `location_name` (modern place/country), `receiver_location` (Ottoman name), `lat`, `long` (decimal degrees, e.g. `37.8746`, `32.4932`) |
| `receivers` | 1 or more | `decree_id`, `receiver_title` |
| `defendants` | 1 | `decree_id`, `defendant_name`, `defendant_category`, `defendant_status` |
| `financial_claims` | 1 | `decree_id`, `amount_gurus`, `amount_akce`, `claim_type`, `quantification`. Leave `normalized_gurus` blank to calculate it (1 guruş = 80 akçe). Use `0` for unquantified claims. |
| `admin_hierarchy` | 1 | `decree_id`, `eyalet`, `sancak`, `kaza`, `karye_or_nefs` |
| `resolutions` | 1 | `decree_id`, `directive_type`, `directive_summary`, `target_authority` |

## Rules of thumb

- **Column names must not change.** You can add extra columns for your own notes; the portal ignores them.
- **Keep spelling consistent.** `defendant_status`, `defendant_category`, `eyalet` and `claim_type` feed the filters and charts, and a typo creates a new category.
  Reuse existing values, and copy from earlier rows.
- **Coordinates** use `.` for decimals and no degree signs. Rows without valid coordinates are kept in the tables but not drawn on the map.
- **Check the result.** After syncing, open `/api/status` (Flask) or run `python scripts/export_data.py`. Warnings list problems such as
  *"defendants: no row for decree_id [57]"* or *"decree_id 99 has no matching row in petitioners"*.
