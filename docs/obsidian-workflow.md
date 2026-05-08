# Obsidian workflow

## Suggested folders

```text
notes/
└─ literature/
   ├─ Literature Index.md
   └─ <paper notes>.md
```

Run the first-run initializer to create these folders, a local config, an empty
taxonomy, and a project-level note template:

```bash
python ~/.codex/skills/zotero-taxonomy-curator/scripts/init_curator_project.py
```

## Note creation

1. Extract Zotero evidence.
2. Build a taxonomy mapping.
3. Create a note from `templates/literature-note-template.md`.
4. Add only the necessary `canonical_tags` and `candidate_tags` to frontmatter.
5. Update the literature index.
6. Validate notes against the taxonomy.

Keep detailed category definitions in `config/taxonomy.yaml`. The note should
record only decisions that affect retrieval, comparison, or later review
writing.

The default template uses Chinese section headings because it is designed as a
finished close-reading note scaffold rather than a generic bilingual form.

For review papers, use the optional review fields and the review-specific
section in the template. Keep the review's core scope in `canonical_tags`; use
`review_scope_tags` only for concepts covered by the review but not central to
its boundary.

For modeling or formula-heavy papers, keep formulas in LaTeX, preserve the
paper's notation where possible, and mark unclear PDF-extracted formulas for
manual verification instead of reconstructing them from memory.

## Validation

```bash
python skills/zotero-taxonomy-curator/scripts/validate_taxonomy_notes.py \
  --taxonomy config/taxonomy.yaml \
  notes/literature
```
