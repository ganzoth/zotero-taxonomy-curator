# Taxonomy design

This project uses a controlled taxonomy to prevent literature notes from
becoming a pile of disconnected keywords.

## Design principles

1. Use stable tags for long-term retrieval.
2. Keep exploratory terms as candidates.
3. Map original Zotero tags instead of discarding them.
4. Promote a candidate only when it improves comparison across papers.
5. Avoid making every phrase in a paper a tag.

## Recommended workflow

```text
observed term
  -> alias or candidate term
  -> canonical tag
  -> merge, keep, or deprecate
```

## Category design

Start with broad categories:

- `document_type`
- `research_topic`
- `theory_or_framework`
- `method_family`
- `data_and_evidence`
- `contribution_type`

Then rename or extend them for your own field.

For example, a transport optimization project may add `problem_family`,
`objective`, and `problem_features`. A medical project may add `population`,
`intervention`, `outcome`, and `study_design`.

