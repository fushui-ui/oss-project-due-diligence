# OSS Project Due Diligence

A read-only GitHub evidence collector and a skill for comparing open-source projects. The collector records repository metadata, recent activity and publication evidence. The skill keeps evidence separate from assessment and hands-on testing.

## Quick start

Python 3.10+; no dependencies. Run at the repository root:

~~~sh
python -B -X utf8 scripts/github_audit.py python/cpython psf/requests --markdown
python -B -m unittest discover -s tests -v
~~~

Omit the Markdown flag for JSON. Public requests require no token; an optional GITHUB_TOKEN can raise your GitHub rate limit. Never commit credentials.

- [Real example](examples/public-audit.md)
- [Methodology](references/methodology.md), [report template](references/report-template.md), and [skill](SKILL.md)

Commit counts are capped samples; a missing GitHub Release is not evidence of no tags or distribution. The collector does not download or execute repository code, and metrics do not establish security or quality.

## Provenance

The author created the existing v1.1 skill. This public edition was prepared with Codex assistance. The public edition keeps the collector and core methodology and adds documentation, offline tests and a dated example.

## Related projects

- [checkpointed-research](https://github.com/fushui-ui/checkpointed-research)
- [dsh-memory-skills](https://github.com/fushui-ui/dsh-memory-skills)
