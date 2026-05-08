# Zotero setup

## Locate your Zotero database

In Zotero, open the data directory from the application preferences. The key
files are usually:

- `zotero.sqlite`
- `storage/`

Copy their paths into `config/local.yaml`.

## First-run initializer

After installing the skill, run the initializer from your project root:

```bash
python ~/.codex/skills/zotero-taxonomy-curator/scripts/init_curator_project.py
```

On Windows:

```powershell
python "$env:USERPROFILE\.codex\skills\zotero-taxonomy-curator\scripts\init_curator_project.py"
```

The initializer tries to detect Zotero's local database from:

1. `ZOTERO_SQLITE`, `ZOTERO_DATA_DIR`, and `ZOTERO_STORAGE_DIR` environment variables;
2. Zotero profile `prefs.js`, including custom `extensions.zotero.dataDir`;
3. common default locations such as `~/Zotero/zotero.sqlite`.

If auto-detection fails, edit `config/local.yaml` manually or rerun with:

```bash
python ~/.codex/skills/zotero-taxonomy-curator/scripts/init_curator_project.py \
  --zotero-sqlite "/path/to/zotero.sqlite" \
  --zotero-storage "/path/to/Zotero/storage" \
  --overwrite
```

## Manual local config

Create a private config file:

```bash
cp config/local.example.yaml config/local.yaml
```

Then edit:

```yaml
zotero:
  sqlite_path: "/path/to/zotero.sqlite"
  storage_dir: "/path/to/Zotero/storage"
```

Do not commit `config/local.yaml`.

## Extract one item

```bash
python skills/zotero-taxonomy-curator/scripts/extract_zotero_evidence.py \
  --config config/local.yaml \
  --item-key ABCD1234 \
  --out output/raw_zotero_item.json
```
