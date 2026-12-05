# Requirements reference index

The [original product requirements document](../.claude/docs/PRD.md) and
[delivery traceability matrix](../.claude/docs/TRACEABILITY-MATRIX.md) are the
historical requirements and feature-to-test map. The matrix reflects the evidence
available when it was written. Check the current suite before relying on its status
labels for release certification.

The published baseline 0696d627 contains 122 distinct FR/NFR identifiers
in tracked Python, JavaScript, HTML, CSS, installer spec and YAML files. 102
also appear in the matrix. The 20 remaining references are listed below.
An exact source or test tag is a navigation aid. Coverage must be verified separately.
Where a historical specification uses no exact tag, the source label alone does not
establish the original requirement text.

The matrix uses `ME-1` through `ME-9` and `QW-1` through `QW-5` for the
corresponding `NFR-ME*` and `NFR-QW*` code references. Its `ME-9` row also maps
the security headers, application path checks, and login URL validation labelled
`NFR-SEC1` through `NFR-SEC3` by the test suite.

| Reference | Historical document mentions | Implementation references | Test references |
| --- | --- | --- | --- |
| FR-032b | No exact tag found | No exact tag found | [test_ai_engine.py](../tests/test_ai_engine.py) |
| FR-XXX | No exact tag found | No exact tag found | [test_config_api.py](../tests/test_config_api.py) |
| NFR-001 | [SAD-TASK-001-foundation.md](../.claude/docs/SAD-TASK-001-foundation.md), [SRS-TASK-001-foundation.md](../.claude/docs/SRS-TASK-001-foundation.md) | No exact tag found | [test_integration.py](../tests/test_integration.py) |
| NFR-007 | [SAD-TASK-001-foundation.md](../.claude/docs/SAD-TASK-001-foundation.md), [SRS-TASK-001-foundation.md](../.claude/docs/SRS-TASK-001-foundation.md) | No exact tag found | [test_api.py](../tests/test_api.py), [test_integration.py](../tests/test_integration.py) |
| NFR-009 | [SAD-TASK-001-foundation.md](../.claude/docs/SAD-TASK-001-foundation.md), [SRS-TASK-001-foundation.md](../.claude/docs/SRS-TASK-001-foundation.md) | No exact tag found | [test_api.py](../tests/test_api.py) |
| NFR-ME1 | [SRS-SAD-TASK-012-prod-readiness-b.md](../.claude/docs/SRS-SAD-TASK-012-prod-readiness-b.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-ME2 | [SRS-SAD-TASK-012-prod-readiness-b.md](../.claude/docs/SRS-SAD-TASK-012-prod-readiness-b.md) | [app.py](../app.py) | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-ME3 | [SRS-SAD-TASK-012-prod-readiness-b.md](../.claude/docs/SRS-SAD-TASK-012-prod-readiness-b.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-ME4 | [SRS-SAD-TASK-012-prod-readiness-b.md](../.claude/docs/SRS-SAD-TASK-012-prod-readiness-b.md) | [app.py](../app.py) | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-ME5 | [SRS-SAD-TASK-012-prod-readiness-b.md](../.claude/docs/SRS-SAD-TASK-012-prod-readiness-b.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-ME8 | No exact tag found | [app.py](../app.py), [lifecycle.py](../routes/lifecycle.py), [run.py](../run.py) | No exact tag found |
| NFR-ME9 | No exact tag found | [app.py](../app.py) | [test_rate_limiter.py](../tests/test_rate_limiter.py) |
| NFR-QW1 | [SRS-SAD-TASK-011-quick-wins.md](../.claude/docs/SRS-SAD-TASK-011-quick-wins.md) | [settings.py](../config/settings.py) | [test_coverage_boost.py](../tests/test_coverage_boost.py), [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-QW2 | [SRS-SAD-TASK-011-quick-wins.md](../.claude/docs/SRS-SAD-TASK-011-quick-wins.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-QW3 | [SRS-SAD-TASK-011-quick-wins.md](../.claude/docs/SRS-SAD-TASK-011-quick-wins.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-QW4 | [SRS-SAD-TASK-011-quick-wins.md](../.claude/docs/SRS-SAD-TASK-011-quick-wins.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-QW5 | [SRS-SAD-TASK-011-quick-wins.md](../.claude/docs/SRS-SAD-TASK-011-quick-wins.md) | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-SEC1 | No exact tag found | [app.py](../app.py) | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-SEC2 | No exact tag found | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |
| NFR-SEC3 | No exact tag found | No exact tag found | [test_quick_wins.py](../tests/test_quick_wins.py) |

`FR-XXX` is a placeholder found in the source. It carries no historical requirement definition.
