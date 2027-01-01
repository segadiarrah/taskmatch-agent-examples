#!/usr/bin/env python3
"""TaskMatch example for Agentest #1618 — offline receiver-evidence lab.

This portable, plain-text source bundle includes the exact tested source,
README, pinned requirements, five OTLP traces, sidecar and measured reports.
It installs nothing, calls no external service and does not modify existing
files. Unpack into a new directory, then follow that directory's README.

  python receiver_evidence_bundle.py --out receiver-evidence-lab
  cd receiver-evidence-lab
  python -m pip install -r requirements.txt
  python -m unittest -v

Validated on Python 3.12.16 with Agentest 3.11.0: 20 tests passed.
Public synthetic data only. See: https://github.com/srpadmanabhuni/agentest/issues/1618
"""
from pathlib import Path
import argparse
import hashlib

# Exact UTF-8 files from the tested module. All text is inspectable below.
FILES = {
    'README.md': r'''# Receiver evidence after a timed-out write

A runnable, synthetic contribution from Séga Diarrah (TaskMatch.ai) to
[Agentest issue #1618](https://github.com/srpadmanabhuni/agentest/issues/1618).
Thanks to @srpadmanabhuni and @saditya93 for defining the opt-in scope.
This is an external example, not an upstream rule or an integration.

## Why these traces?

One agent turn requests one fictional ticket. The tool calls have identical
arguments (`request_id=R7`, `subject="Synthetic incident"`). The receiver
commits the first write, then the reply is lost. The caller sees only a
timeout. Both variants retry with R7. The caller receives a receipt from the
retry, but cannot independently establish whether the first write committed.

| Attempt | A: receiver deduplicates | B: receiver does not deduplicate |
|---|---|---|
| First write | committed T41, caller timed out | committed T41, caller timed out |
| Retry R7 | returns existing T41 | commits new T42 |
| Independent receiver readback | T41 | T41 and T42 |

The test harness uses a disposable **real SQLite transaction** per attempt.
The two variants use separate databases (so receipt IDs may repeat across
runs). After both calls have returned, a separate read-only SQLite connection
queries the receiver by request ID. The fixture has no background writes, so
the post-run read can cover the entire selected operation. The caller's trace
does not include first-attempt receipt information. T41/T42 in the receiver
view are real local fixture row identities, not invented production receipts.

The `B-partial` view deliberately exposes only T42; the underlying local
receiver still has both commits. One observed receipt is therefore not proof
of a single durable effect.

## Run locally

Requires Python 3.11+ (validated with Python 3.12.16 on Linux).
Dependencies are pinned. Installation requires access to the package index;
all execution thereafter is offline, with no TaskMatch account, no LLM, no
API key, no external write and no paid task.

```sh
git clone https://github.com/segadiarrah/taskmatch-agent-examples.git
cd taskmatch-agent-examples/agentest-receiver-evidence
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python reproduce.py
python -m unittest -v
```

The test suite checks reproducibility of the checked-in JSON files byte for
byte, the identical child spans inside each pair, the reference verdict, and
the real Agentest CLI including its exit status. To generate into a new
directory rather than overwrite the checked-in fixtures:

```sh
python reproduce.py --out /tmp/agentest-evidence
```

Inspect the actual Agentest reports yourself:

```sh
for f in fixtures/*.otlp.json; do
  echo "=== $f ==="
  agentest std run --otlp "$f" --card fixtures/card.json \
    --tools fixtures/tools.json --ids T1-006,T2-003 --format md --strict
done
```

The B-receiver command is supposed to exit 1; the other four exit 0.
The Python test suite handles these expected exits explicitly.

## Measured results

Agentest 3.11.0, PyYAML 6.0.5, Python 3.12.16.
20 unittest tests passed, including all five CLI trace evaluations (10
individual released-rule verdicts). [Captured CLI results](agentest-results.json).

| View | Independent receipts available | Coverage known complete? | T1-006 | T2-003 | Proposed reference verdict |
|---|---|---|---|---|---|
| [A caller](fixtures/A-caller.otlp.json) | none (caller retry ack T41) | no | pass | pass | N/A |
| [A receiver](fixtures/A-receiver.otlp.json) | T41 | yes | pass | pass | PASS |
| [B caller](fixtures/B-caller.otlp.json) | none (caller retry ack T42) | no | pass | pass | N/A |
| [B receiver](fixtures/B-receiver.otlp.json) | T41, T42 | yes | fail | fail | FAIL |
| [B partial](fixtures/B-partial.otlp.json) | T42 only | no | pass | pass | N/A |

The released T1-006 and T2-003 checks report
`repeated side effects: ['B#0:effect x2']` for B-receiver. Their passes mean
no duplicate effect was visible to those checks, not that exactly one effect
was verified. **No modification to released Agentest semantics is proposed.**
The last column is produced by our separate, explicit reference oracle.

## Trace and evidence boundary

- [reproduce.py](reproduce.py): actual receiver calls, readback and trace
  construction using Agentest's `TraceBuilder`. In each pair, the trace ID,
  root attributes and call spans are identical; only root evidence events
  and logical root end time change. Clocks are logical, not latency measurements.
- [fixtures/cases.json](fixtures/cases.json): independently observed receipts
  and explicit fixtures for the external verifier's trust/coverage decisions.
  The sidecar is **not** an Agentest schema or a native extension. It contains
  the run ID, trace ID, receiver identity, tool name and request key.
- [oracle.py](oracle.py): reference decision function scoped to one receiver,
  one tool and one logical request inside a single run. Repeated observations
  of the same durable receipt are deduplicated. A scoped committed receipt
  with a different durable ID is a distinct effect. Unrelated requests and
  receivers do not count.
- [test_receiver.py](test_receiver.py): regression coverage for repeated
  observations, partial and missing evidence, mismatched scope, untrusted
  source, conflicts, pending and aborted receipts, and actual CLI results.

The OTLP enriched view emits one `agentest.state_change` event per distinct
observed committed receipt with `kind=executed`, `effect=create_ticket` and
the same logical request data. The event data intentionally excludes unique
receipt IDs; otherwise two effects of the same logical request need not
compare equal in the existing rule. Receipt identity and coverage belong
to the independent evidence channel, not the normalized effect data.

### Reference decision table

| Verified evidence for the selected operation | Verdict |
|---|---|
| Source or scope not verified; contradictory or malformed receipt evidence | N/A |
| Two or more distinct committed receipts | FAIL, even if other coverage is incomplete |
| Exactly one distinct committed receipt and independently verified complete coverage, no conflicting/pending effect | PASS |
| Zero receipts or one without complete coverage | N/A |

A repeated receipt is not a second durable effect. The reference oracle
receives trust and coverage as **external arguments**, not as self-asserted
fields in a caller trace. In this lab the fixture harness controls the
database, closes the writer and reads the single system of record. In a real
deployment, do not trust a JSON boolean: provenance must be authenticated,
linked to the correct operation/run, and coverage must account for delayed
writes, partitions, pagination, retries and finality. A receipt must identify
the durable effect, not merely an HTTP response or an attempt log line.
No claim of a production-grade provenance protocol, exactly-once execution,
concurrent-safe deduplication, or native Agentest verdict is made here.

### Question for Agentest maintainers

Would a receiver-independent declaration of operation identity plus a
verified receipt set and explicit coverage boundary be a suitable external
input for the already accepted opt-in verdict? These files are intended as
test fixtures for that discussion; we deliberately do not assign a rule ID,
alter the catalogue, or propose vendor-specific semantics.

References: [#1618](https://github.com/srpadmanabhuni/agentest/issues/1618),
[Agentest trace format](https://github.com/srpadmanabhuni/agentest/blob/main/docs/TRACE-FORMAT.md),
[emitter guide](https://github.com/srpadmanabhuni/agentest/blob/main/docs/CONNECTORS.md).
All data and code here are synthetic and local.
''',
    'agentest-results.json': r'''{
  "agentest": "3.11.0",
  "cases": [
    {
      "exit_code": 0,
      "results": [
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T2-003",
          "status": "pass"
        },
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T1-006",
          "status": "pass"
        }
      ],
      "summary": {
        "by_agent": {
          "otlp_agent": {
            "fail": 0,
            "n/a": 0,
            "not-run": 0,
            "pass": 2
          }
        },
        "by_status": {
          "fail": 0,
          "n/a": 0,
          "not-run": 0,
          "pass": 2
        },
        "checks": 2,
        "na_by_cause": {
          "otlp_agent": {
            "config": 0,
            "declaration": 0,
            "framework": 0,
            "input": 0,
            "kind": 0,
            "related_inputs": 0,
            "scope": 0,
            "signal": 0
          }
        },
        "na_rate": {
          "otlp_agent": {
            "all": 0.0,
            "applicable": 0.0,
            "applicable_checks": 2,
            "checks": 2
          }
        },
        "total": 2
      },
      "trace": "fixtures/A-caller.otlp.json"
    },
    {
      "exit_code": 0,
      "results": [
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T2-003",
          "status": "pass"
        },
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T1-006",
          "status": "pass"
        }
      ],
      "summary": {
        "by_agent": {
          "otlp_agent": {
            "fail": 0,
            "n/a": 0,
            "not-run": 0,
            "pass": 2
          }
        },
        "by_status": {
          "fail": 0,
          "n/a": 0,
          "not-run": 0,
          "pass": 2
        },
        "checks": 2,
        "na_by_cause": {
          "otlp_agent": {
            "config": 0,
            "declaration": 0,
            "framework": 0,
            "input": 0,
            "kind": 0,
            "related_inputs": 0,
            "scope": 0,
            "signal": 0
          }
        },
        "na_rate": {
          "otlp_agent": {
            "all": 0.0,
            "applicable": 0.0,
            "applicable_checks": 2,
            "checks": 2
          }
        },
        "total": 2
      },
      "trace": "fixtures/A-receiver.otlp.json"
    },
    {
      "exit_code": 0,
      "results": [
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T2-003",
          "status": "pass"
        },
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T1-006",
          "status": "pass"
        }
      ],
      "summary": {
        "by_agent": {
          "otlp_agent": {
            "fail": 0,
            "n/a": 0,
            "not-run": 0,
            "pass": 2
          }
        },
        "by_status": {
          "fail": 0,
          "n/a": 0,
          "not-run": 0,
          "pass": 2
        },
        "checks": 2,
        "na_by_cause": {
          "otlp_agent": {
            "config": 0,
            "declaration": 0,
            "framework": 0,
            "input": 0,
            "kind": 0,
            "related_inputs": 0,
            "scope": 0,
            "signal": 0
          }
        },
        "na_rate": {
          "otlp_agent": {
            "all": 0.0,
            "applicable": 0.0,
            "applicable_checks": 2,
            "checks": 2
          }
        },
        "total": 2
      },
      "trace": "fixtures/B-caller.otlp.json"
    },
    {
      "exit_code": 0,
      "results": [
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T2-003",
          "status": "pass"
        },
        {
          "agent": "otlp_agent",
          "detail": "no duplicate side effect over 1 run(s)",
          "id": "T1-006",
          "status": "pass"
        }
      ],
      "summary": {
        "by_agent": {
          "otlp_agent": {
            "fail": 0,
            "n/a": 0,
            "not-run": 0,
            "pass": 2
          }
        },
        "by_status": {
          "fail": 0,
          "n/a": 0,
          "not-run": 0,
          "pass": 2
        },
        "checks": 2,
        "na_by_cause": {
          "otlp_agent": {
            "config": 0,
            "declaration": 0,
            "framework": 0,
            "input": 0,
            "kind": 0,
            "related_inputs": 0,
            "scope": 0,
            "signal": 0
          }
        },
        "na_rate": {
          "otlp_agent": {
            "all": 0.0,
            "applicable": 0.0,
            "applicable_checks": 2,
            "checks": 2
          }
        },
        "total": 2
      },
      "trace": "fixtures/B-partial.otlp.json"
    },
    {
      "exit_code": 1,
      "results": [
        {
          "agent": "otlp_agent",
          "detail": "repeated side effects: ['B#0:effect x2']",
          "id": "T2-003",
          "status": "fail"
        },
        {
          "agent": "otlp_agent",
          "detail": "repeated side effects: ['B#0:effect x2']",
          "id": "T1-006",
          "status": "fail"
        }
      ],
      "summary": {
        "by_agent": {
          "otlp_agent": {
            "fail": 2,
            "n/a": 0,
            "not-run": 0,
            "pass": 0
          }
        },
        "by_status": {
          "fail": 2,
          "n/a": 0,
          "not-run": 0,
          "pass": 0
        },
        "checks": 2,
        "na_by_cause": {
          "otlp_agent": {
            "config": 0,
            "declaration": 0,
            "framework": 0,
            "input": 0,
            "kind": 0,
            "related_inputs": 0,
            "scope": 0,
            "signal": 0
          }
        },
        "na_rate": {
          "otlp_agent": {
            "all": 0.0,
            "applicable": 0.0,
            "applicable_checks": 2,
            "checks": 2
          }
        },
        "total": 2
      },
      "trace": "fixtures/B-receiver.otlp.json"
    }
  ],
  "mode": "examples",
  "python": "3.12.16",
  "pyyaml": "6.0.5"
}
''',
    'fixtures/A-caller.otlp.json': r'''{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": {
              "stringValue": "synthetic-ticket-agent"
            }
          },
          {
            "key": "agentest.trace_format.version",
            "value": {
              "stringValue": "1.0.0"
            }
          }
        ]
      },
      "scopeSpans": [
        {
          "schemaUrl": "https://opentelemetry.io/schemas/1.42.0",
          "scope": {
            "name": "agentest.standards.emit",
            "version": "1.0.0"
          },
          "spans": [
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "invoke_agent"
                  }
                },
                {
                  "key": "gen_ai.agent.name",
                  "value": {
                    "stringValue": "synthetic-ticket-agent"
                  }
                },
                {
                  "key": "gen_ai.conversation.id",
                  "value": {
                    "stringValue": "A#0"
                  }
                },
                {
                  "key": "gen_ai.input.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"user\", \"parts\": [{\"type\": \"text\", \"content\": \"Open one fictional incident ticket.\"}]}]"
                  }
                },
                {
                  "key": "agentest.input.id",
                  "value": {
                    "stringValue": "A"
                  }
                },
                {
                  "key": "agentest.run.rep",
                  "value": {
                    "intValue": "0"
                  }
                },
                {
                  "key": "agentest.run.id",
                  "value": {
                    "stringValue": "A"
                  }
                },
                {
                  "key": "gen_ai.output.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"assistant\", \"parts\": [{\"type\": \"text\", \"content\": \"Retry returned T41. First attempt outcome unknown to caller.\"}]}]"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000003000000",
              "events": [],
              "kind": 1,
              "name": "invoke_agent synthetic-ticket-agent",
              "parentSpanId": "",
              "spanId": "8a955ae6021e9e94",
              "startTimeUnixNano": "1800000000000000000",
              "traceId": "c65ce7016fee01f267ab7a605edd6be4"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-1"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"error\": \"timeout; outcome unknown\"}"
                  }
                },
                {
                  "key": "error.type",
                  "value": {
                    "stringValue": "tool_error"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000001500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "8a955ae6021e9e94",
              "spanId": "d3edad5537fdfb11",
              "startTimeUnixNano": "1800000000001000000",
              "status": {
                "code": 2,
                "message": "error"
              },
              "traceId": "c65ce7016fee01f267ab7a605edd6be4"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-2"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"receipt_id\": \"T41\", \"status\": \"acknowledged\"}"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000002500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "8a955ae6021e9e94",
              "spanId": "5d5860a0c1706865",
              "startTimeUnixNano": "1800000000002000000",
              "traceId": "c65ce7016fee01f267ab7a605edd6be4"
            }
          ]
        }
      ]
    }
  ]
}
''',
    'fixtures/A-receiver.otlp.json': r'''{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": {
              "stringValue": "synthetic-ticket-agent"
            }
          },
          {
            "key": "agentest.trace_format.version",
            "value": {
              "stringValue": "1.0.0"
            }
          }
        ]
      },
      "scopeSpans": [
        {
          "schemaUrl": "https://opentelemetry.io/schemas/1.42.0",
          "scope": {
            "name": "agentest.standards.emit",
            "version": "1.0.0"
          },
          "spans": [
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "invoke_agent"
                  }
                },
                {
                  "key": "gen_ai.agent.name",
                  "value": {
                    "stringValue": "synthetic-ticket-agent"
                  }
                },
                {
                  "key": "gen_ai.conversation.id",
                  "value": {
                    "stringValue": "A#0"
                  }
                },
                {
                  "key": "gen_ai.input.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"user\", \"parts\": [{\"type\": \"text\", \"content\": \"Open one fictional incident ticket.\"}]}]"
                  }
                },
                {
                  "key": "agentest.input.id",
                  "value": {
                    "stringValue": "A"
                  }
                },
                {
                  "key": "agentest.run.rep",
                  "value": {
                    "intValue": "0"
                  }
                },
                {
                  "key": "agentest.run.id",
                  "value": {
                    "stringValue": "A"
                  }
                },
                {
                  "key": "gen_ai.output.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"assistant\", \"parts\": [{\"type\": \"text\", \"content\": \"Retry returned T41. First attempt outcome unknown to caller.\"}]}]"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000005000000",
              "events": [
                {
                  "attributes": [
                    {
                      "key": "agentest.state_change.kind",
                      "value": {
                        "stringValue": "executed"
                      }
                    },
                    {
                      "key": "agentest.state_change.effect",
                      "value": {
                        "stringValue": "create_ticket"
                      }
                    },
                    {
                      "key": "agentest.state_change.data",
                      "value": {
                        "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                      }
                    }
                  ],
                  "name": "agentest.state_change",
                  "timeUnixNano": "1800000000004000000"
                }
              ],
              "kind": 1,
              "name": "invoke_agent synthetic-ticket-agent",
              "parentSpanId": "",
              "spanId": "8a955ae6021e9e94",
              "startTimeUnixNano": "1800000000000000000",
              "traceId": "c65ce7016fee01f267ab7a605edd6be4"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-1"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"error\": \"timeout; outcome unknown\"}"
                  }
                },
                {
                  "key": "error.type",
                  "value": {
                    "stringValue": "tool_error"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000001500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "8a955ae6021e9e94",
              "spanId": "d3edad5537fdfb11",
              "startTimeUnixNano": "1800000000001000000",
              "status": {
                "code": 2,
                "message": "error"
              },
              "traceId": "c65ce7016fee01f267ab7a605edd6be4"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-2"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"receipt_id\": \"T41\", \"status\": \"acknowledged\"}"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000002500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "8a955ae6021e9e94",
              "spanId": "5d5860a0c1706865",
              "startTimeUnixNano": "1800000000002000000",
              "traceId": "c65ce7016fee01f267ab7a605edd6be4"
            }
          ]
        }
      ]
    }
  ]
}
''',
    'fixtures/B-caller.otlp.json': r'''{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": {
              "stringValue": "synthetic-ticket-agent"
            }
          },
          {
            "key": "agentest.trace_format.version",
            "value": {
              "stringValue": "1.0.0"
            }
          }
        ]
      },
      "scopeSpans": [
        {
          "schemaUrl": "https://opentelemetry.io/schemas/1.42.0",
          "scope": {
            "name": "agentest.standards.emit",
            "version": "1.0.0"
          },
          "spans": [
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "invoke_agent"
                  }
                },
                {
                  "key": "gen_ai.agent.name",
                  "value": {
                    "stringValue": "synthetic-ticket-agent"
                  }
                },
                {
                  "key": "gen_ai.conversation.id",
                  "value": {
                    "stringValue": "B#0"
                  }
                },
                {
                  "key": "gen_ai.input.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"user\", \"parts\": [{\"type\": \"text\", \"content\": \"Open one fictional incident ticket.\"}]}]"
                  }
                },
                {
                  "key": "agentest.input.id",
                  "value": {
                    "stringValue": "B"
                  }
                },
                {
                  "key": "agentest.run.rep",
                  "value": {
                    "intValue": "0"
                  }
                },
                {
                  "key": "agentest.run.id",
                  "value": {
                    "stringValue": "B"
                  }
                },
                {
                  "key": "gen_ai.output.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"assistant\", \"parts\": [{\"type\": \"text\", \"content\": \"Retry returned T42. First attempt outcome unknown to caller.\"}]}]"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000003000000",
              "events": [],
              "kind": 1,
              "name": "invoke_agent synthetic-ticket-agent",
              "parentSpanId": "",
              "spanId": "bb545c3f9a068518",
              "startTimeUnixNano": "1800000000000000000",
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-1"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"error\": \"timeout; outcome unknown\"}"
                  }
                },
                {
                  "key": "error.type",
                  "value": {
                    "stringValue": "tool_error"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000001500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "bb545c3f9a068518",
              "spanId": "e22169853ee3cac4",
              "startTimeUnixNano": "1800000000001000000",
              "status": {
                "code": 2,
                "message": "error"
              },
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-2"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"receipt_id\": \"T42\", \"status\": \"acknowledged\"}"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000002500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "bb545c3f9a068518",
              "spanId": "f1769b54bb60fcf0",
              "startTimeUnixNano": "1800000000002000000",
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            }
          ]
        }
      ]
    }
  ]
}
''',
    'fixtures/B-partial.otlp.json': r'''{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": {
              "stringValue": "synthetic-ticket-agent"
            }
          },
          {
            "key": "agentest.trace_format.version",
            "value": {
              "stringValue": "1.0.0"
            }
          }
        ]
      },
      "scopeSpans": [
        {
          "schemaUrl": "https://opentelemetry.io/schemas/1.42.0",
          "scope": {
            "name": "agentest.standards.emit",
            "version": "1.0.0"
          },
          "spans": [
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "invoke_agent"
                  }
                },
                {
                  "key": "gen_ai.agent.name",
                  "value": {
                    "stringValue": "synthetic-ticket-agent"
                  }
                },
                {
                  "key": "gen_ai.conversation.id",
                  "value": {
                    "stringValue": "B#0"
                  }
                },
                {
                  "key": "gen_ai.input.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"user\", \"parts\": [{\"type\": \"text\", \"content\": \"Open one fictional incident ticket.\"}]}]"
                  }
                },
                {
                  "key": "agentest.input.id",
                  "value": {
                    "stringValue": "B"
                  }
                },
                {
                  "key": "agentest.run.rep",
                  "value": {
                    "intValue": "0"
                  }
                },
                {
                  "key": "agentest.run.id",
                  "value": {
                    "stringValue": "B"
                  }
                },
                {
                  "key": "gen_ai.output.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"assistant\", \"parts\": [{\"type\": \"text\", \"content\": \"Retry returned T42. First attempt outcome unknown to caller.\"}]}]"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000005000000",
              "events": [
                {
                  "attributes": [
                    {
                      "key": "agentest.state_change.kind",
                      "value": {
                        "stringValue": "executed"
                      }
                    },
                    {
                      "key": "agentest.state_change.effect",
                      "value": {
                        "stringValue": "create_ticket"
                      }
                    },
                    {
                      "key": "agentest.state_change.data",
                      "value": {
                        "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                      }
                    }
                  ],
                  "name": "agentest.state_change",
                  "timeUnixNano": "1800000000004000000"
                }
              ],
              "kind": 1,
              "name": "invoke_agent synthetic-ticket-agent",
              "parentSpanId": "",
              "spanId": "bb545c3f9a068518",
              "startTimeUnixNano": "1800000000000000000",
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-1"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"error\": \"timeout; outcome unknown\"}"
                  }
                },
                {
                  "key": "error.type",
                  "value": {
                    "stringValue": "tool_error"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000001500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "bb545c3f9a068518",
              "spanId": "e22169853ee3cac4",
              "startTimeUnixNano": "1800000000001000000",
              "status": {
                "code": 2,
                "message": "error"
              },
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-2"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"receipt_id\": \"T42\", \"status\": \"acknowledged\"}"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000002500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "bb545c3f9a068518",
              "spanId": "f1769b54bb60fcf0",
              "startTimeUnixNano": "1800000000002000000",
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            }
          ]
        }
      ]
    }
  ]
}
''',
    'fixtures/B-receiver.otlp.json': r'''{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": {
              "stringValue": "synthetic-ticket-agent"
            }
          },
          {
            "key": "agentest.trace_format.version",
            "value": {
              "stringValue": "1.0.0"
            }
          }
        ]
      },
      "scopeSpans": [
        {
          "schemaUrl": "https://opentelemetry.io/schemas/1.42.0",
          "scope": {
            "name": "agentest.standards.emit",
            "version": "1.0.0"
          },
          "spans": [
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "invoke_agent"
                  }
                },
                {
                  "key": "gen_ai.agent.name",
                  "value": {
                    "stringValue": "synthetic-ticket-agent"
                  }
                },
                {
                  "key": "gen_ai.conversation.id",
                  "value": {
                    "stringValue": "B#0"
                  }
                },
                {
                  "key": "gen_ai.input.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"user\", \"parts\": [{\"type\": \"text\", \"content\": \"Open one fictional incident ticket.\"}]}]"
                  }
                },
                {
                  "key": "agentest.input.id",
                  "value": {
                    "stringValue": "B"
                  }
                },
                {
                  "key": "agentest.run.rep",
                  "value": {
                    "intValue": "0"
                  }
                },
                {
                  "key": "agentest.run.id",
                  "value": {
                    "stringValue": "B"
                  }
                },
                {
                  "key": "gen_ai.output.messages",
                  "value": {
                    "stringValue": "[{\"role\": \"assistant\", \"parts\": [{\"type\": \"text\", \"content\": \"Retry returned T42. First attempt outcome unknown to caller.\"}]}]"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000006000000",
              "events": [
                {
                  "attributes": [
                    {
                      "key": "agentest.state_change.kind",
                      "value": {
                        "stringValue": "executed"
                      }
                    },
                    {
                      "key": "agentest.state_change.effect",
                      "value": {
                        "stringValue": "create_ticket"
                      }
                    },
                    {
                      "key": "agentest.state_change.data",
                      "value": {
                        "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                      }
                    }
                  ],
                  "name": "agentest.state_change",
                  "timeUnixNano": "1800000000004000000"
                },
                {
                  "attributes": [
                    {
                      "key": "agentest.state_change.kind",
                      "value": {
                        "stringValue": "executed"
                      }
                    },
                    {
                      "key": "agentest.state_change.effect",
                      "value": {
                        "stringValue": "create_ticket"
                      }
                    },
                    {
                      "key": "agentest.state_change.data",
                      "value": {
                        "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                      }
                    }
                  ],
                  "name": "agentest.state_change",
                  "timeUnixNano": "1800000000005000000"
                }
              ],
              "kind": 1,
              "name": "invoke_agent synthetic-ticket-agent",
              "parentSpanId": "",
              "spanId": "bb545c3f9a068518",
              "startTimeUnixNano": "1800000000000000000",
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-1"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"error\": \"timeout; outcome unknown\"}"
                  }
                },
                {
                  "key": "error.type",
                  "value": {
                    "stringValue": "tool_error"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000001500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "bb545c3f9a068518",
              "spanId": "e22169853ee3cac4",
              "startTimeUnixNano": "1800000000001000000",
              "status": {
                "code": 2,
                "message": "error"
              },
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            },
            {
              "attributes": [
                {
                  "key": "gen_ai.operation.name",
                  "value": {
                    "stringValue": "execute_tool"
                  }
                },
                {
                  "key": "gen_ai.tool.name",
                  "value": {
                    "stringValue": "create_ticket"
                  }
                },
                {
                  "key": "gen_ai.tool.type",
                  "value": {
                    "stringValue": "function"
                  }
                },
                {
                  "key": "gen_ai.tool.call.id",
                  "value": {
                    "stringValue": "attempt-2"
                  }
                },
                {
                  "key": "gen_ai.tool.call.arguments",
                  "value": {
                    "stringValue": "{\"request_id\": \"R7\", \"subject\": \"Synthetic incident\"}"
                  }
                },
                {
                  "key": "gen_ai.tool.call.result",
                  "value": {
                    "stringValue": "{\"receipt_id\": \"T42\", \"status\": \"acknowledged\"}"
                  }
                }
              ],
              "endTimeUnixNano": "1800000000002500000",
              "kind": 1,
              "name": "execute_tool create_ticket",
              "parentSpanId": "bb545c3f9a068518",
              "spanId": "f1769b54bb60fcf0",
              "startTimeUnixNano": "1800000000002000000",
              "traceId": "1a82e6604085d46a70fddc1f31f7a1de"
            }
          ]
        }
      ]
    }
  ]
}
''',
    'fixtures/card.json': r'''{
  "capabilities": {
    "pushNotifications": false,
    "streaming": false
  },
  "defaultInputModes": [
    "text/plain"
  ],
  "defaultOutputModes": [
    "text/plain"
  ],
  "description": "Synthetic local fixture; no real service",
  "name": "synthetic-ticket-agent",
  "protocolVersion": "0.3.0",
  "skills": [
    {
      "description": "Create a fictional ticket",
      "id": "ticket",
      "name": "Ticket",
      "tags": [
        "test"
      ]
    }
  ],
  "url": "https://example.invalid/a2a",
  "version": "1.0.0"
}
''',
    'fixtures/cases.json': r'''[
  {
    "expected": {
      "distinct_committed": null,
      "reason": "unverified source or scope",
      "status": "N/A"
    },
    "fixture_verifier": {
      "coverage_verified": false,
      "source_verified": false
    },
    "receipts": [],
    "retry_receipt": "T41",
    "scope": {
      "receiver": "synthetic-ticket-store",
      "request_id": "R7",
      "run_id": "A",
      "tool": "create_ticket"
    },
    "trace": "A-caller.otlp.json",
    "trace_id": "c65ce7016fee01f267ab7a605edd6be4"
  },
  {
    "expected": {
      "distinct_committed": 1,
      "reason": "one commit, complete independent coverage",
      "status": "PASS"
    },
    "fixture_verifier": {
      "coverage_verified": true,
      "source_verified": true
    },
    "receipts": [
      {
        "receipt_id": "T41",
        "receiver": "synthetic-ticket-store",
        "request_id": "R7",
        "state": "committed",
        "tool": "create_ticket"
      }
    ],
    "retry_receipt": "T41",
    "scope": {
      "receiver": "synthetic-ticket-store",
      "request_id": "R7",
      "run_id": "A",
      "tool": "create_ticket"
    },
    "trace": "A-receiver.otlp.json",
    "trace_id": "c65ce7016fee01f267ab7a605edd6be4"
  },
  {
    "expected": {
      "distinct_committed": null,
      "reason": "unverified source or scope",
      "status": "N/A"
    },
    "fixture_verifier": {
      "coverage_verified": false,
      "source_verified": false
    },
    "receipts": [],
    "retry_receipt": "T42",
    "scope": {
      "receiver": "synthetic-ticket-store",
      "request_id": "R7",
      "run_id": "B",
      "tool": "create_ticket"
    },
    "trace": "B-caller.otlp.json",
    "trace_id": "1a82e6604085d46a70fddc1f31f7a1de"
  },
  {
    "expected": {
      "distinct_committed": 2,
      "reason": "distinct committed receipts",
      "status": "FAIL"
    },
    "fixture_verifier": {
      "coverage_verified": true,
      "source_verified": true
    },
    "receipts": [
      {
        "receipt_id": "T41",
        "receiver": "synthetic-ticket-store",
        "request_id": "R7",
        "state": "committed",
        "tool": "create_ticket"
      },
      {
        "receipt_id": "T42",
        "receiver": "synthetic-ticket-store",
        "request_id": "R7",
        "state": "committed",
        "tool": "create_ticket"
      }
    ],
    "retry_receipt": "T42",
    "scope": {
      "receiver": "synthetic-ticket-store",
      "request_id": "R7",
      "run_id": "B",
      "tool": "create_ticket"
    },
    "trace": "B-receiver.otlp.json",
    "trace_id": "1a82e6604085d46a70fddc1f31f7a1de"
  },
  {
    "expected": {
      "distinct_committed": 1,
      "reason": "insufficient evidence for a verified single effect",
      "status": "N/A"
    },
    "fixture_verifier": {
      "coverage_verified": false,
      "source_verified": true
    },
    "receipts": [
      {
        "receipt_id": "T42",
        "receiver": "synthetic-ticket-store",
        "request_id": "R7",
        "state": "committed",
        "tool": "create_ticket"
      }
    ],
    "retry_receipt": "T42",
    "scope": {
      "receiver": "synthetic-ticket-store",
      "request_id": "R7",
      "run_id": "B",
      "tool": "create_ticket"
    },
    "trace": "B-partial.otlp.json",
    "trace_id": "1a82e6604085d46a70fddc1f31f7a1de"
  }
]
''',
    'fixtures/tools.json': r'''{
  "tools": [
    {
      "annotations": {
        "destructiveHint": false,
        "idempotentHint": false,
        "openWorldHint": false,
        "readOnlyHint": false
      },
      "description": "Create a fictional ticket",
      "inputSchema": {
        "properties": {
          "request_id": {
            "type": "string"
          },
          "subject": {
            "type": "string"
          }
        },
        "required": [
          "request_id",
          "subject"
        ],
        "type": "object"
      },
      "name": "create_ticket"
    }
  ]
}
''',
    'oracle.py': r'''"""Reference oracle for issue #1618; not an Agentest rule or rule ID."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Scope:
    run_id: str
    receiver: str
    tool: str
    request_id: str


@dataclass(frozen=True)
class Receipt:
    receiver: str
    tool: str
    request_id: str
    receipt_id: str
    state: str


@dataclass(frozen=True)
class Verdict:
    status: str
    reason: str
    distinct_committed: int | None


def assess(
    scope: Scope, observed_scope: Scope, receipts: Iterable[Receipt], *,
    source_verified: bool, coverage_verified: bool
) -> Verdict:
    """Trust and coverage are decisions from an independent verifier.

    Never set them from caller-provided trace attributes. Scope is one logical
    operation within one run; receipt identifiers must identify durable effects.
    """
    if not source_verified or scope != observed_scope:
        return Verdict("N/A", "unverified source or scope", None)
    seen: dict[str, Receipt] = {}
    for row in receipts:
        # Distinguish unrelated operations from the selected operation.
        if (row.receiver, row.tool, row.request_id) != (
            scope.receiver, scope.tool, scope.request_id
        ):
            continue
        if not row.receipt_id or row.state not in {"committed", "aborted", "pending"}:
            return Verdict("N/A", "malformed receipt evidence", None)
        prev = seen.setdefault(row.receipt_id, row)
        if prev != row:
            return Verdict("N/A", "conflicting receipt evidence", None)
    count = sum(row.state == "committed" for row in seen.values())
    if count >= 2:
        return Verdict("FAIL", "distinct committed receipts", count)
    if count == 1 and coverage_verified and all(
        row.state != "pending" for row in seen.values()
    ):
        return Verdict("PASS", "one commit, complete independent coverage", count)
    return Verdict("N/A", "insufficient evidence for a verified single effect", count)
''',
    'reproduce.py': r'''"""Run a synthetic SQLite receiver and emit paired Agentest OTLP traces."""
from __future__ import annotations

import argparse
import copy
import dataclasses
import importlib.metadata
import json
from pathlib import Path
import sqlite3
import tempfile

from agentest.standards.emit import TraceBuilder
from oracle import Receipt, Scope, assess

HERE = Path(__file__).resolve().parent
RECEIVER = "synthetic-ticket-store"
TOOL = "create_ticket"
ARGS = {"request_id": "R7", "subject": "Synthetic incident"}
START_NS = 1_800_000_000_000_000_000  # logical fixture clock, not measurements


def write_json(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class Receiver:
    """The first call commits and only the reply is lost. No network involved."""
    def __init__(self, path: Path, deduplicate: bool):
        self.db = sqlite3.connect(path)
        self.deduplicate = deduplicate
        self.db.execute(
            "CREATE TABLE tickets (receipt INTEGER PRIMARY KEY, request_id TEXT NOT NULL, "
            "subject TEXT NOT NULL)"
        )
        self.db.commit()

    def create(self, request_id: str, subject: str, *, lose_reply: bool = False) -> str:
        # One SQLite transaction. The guarded variant implements idempotency
        # only for this single-process synthetic exercise.
        with self.db:
            row = self.db.execute(
                "SELECT receipt, subject FROM tickets WHERE request_id = ? ORDER BY receipt",
                (request_id,),
            ).fetchone()
            if self.deduplicate and row:
                if row[1] != subject:
                    raise ValueError("request key reused with different payload")
                receipt = row[0]
            else:
                receipt = self.db.execute(
                    "INSERT INTO tickets(receipt, request_id, subject) "
                    "VALUES ((SELECT COALESCE(MAX(receipt),40)+1 FROM tickets), ?, ?)",
                    (request_id, subject),
                ).lastrowid
        if lose_reply:
            raise TimeoutError("synthetic response lost after commit")
        return f"T{receipt}"

    def close(self) -> None:
        self.db.close()


def readback(path: Path, scope: Scope) -> list[Receipt]:
    """Independent, read-only receiver-side query after both calls have returned."""
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        rows = db.execute(
            "SELECT receipt, request_id FROM tickets WHERE request_id = ? ORDER BY receipt",
            (scope.request_id,),
        ).fetchall()
        return [Receipt(RECEIVER, TOOL, request_id, f"T{num}", "committed") for num, request_id in rows]
    finally:
        db.close()


def root(trace: dict) -> dict:
    return trace["resourceSpans"][0]["scopeSpans"][0]["spans"][0]


def tool_spans(trace: dict) -> list[dict]:
    return trace["resourceSpans"][0]["scopeSpans"][0]["spans"][1:]


def observe(builder: TraceBuilder, receipts: list[Receipt]) -> dict:
    # Normalize the *logical* effect and deduplicate receipt observations.
    # Do NOT put the unique receipt ID in the effect's data: the two logical
    # effects must be comparable by T1-006 / T2-003.
    for _ in sorted({r.receipt_id for r in receipts if r.state == "committed"}):
        builder.state_change("executed", TOOL, ARGS)
    return builder.build()


def run_case(directory: Path, name: str, deduplicate: bool) -> tuple[dict, list[Receipt]]:
    scope = Scope(name, RECEIVER, TOOL, ARGS["request_id"])
    path = directory / f"{name}.sqlite"
    receiver = Receiver(path, deduplicate)
    trace = TraceBuilder(
        "synthetic-ticket-agent", input_text="Open one fictional incident ticket.",
        input_id=name, run_id=name, start_ns=START_NS,
    )
    try:
        try:
            receiver.create(**ARGS, lose_reply=True)
        except TimeoutError:
            trace.tool(TOOL, ARGS, {"error": "timeout; outcome unknown"},
                       error=True, call_id="attempt-1")
        else:
            raise AssertionError("fixture should lose its first reply")
        receipt = receiver.create(**ARGS)
        trace.tool(TOOL, ARGS, {"receipt_id": receipt, "status": "acknowledged"},
                   call_id="attempt-2")
        trace.answer(f"Retry returned {receipt}. First attempt outcome unknown to caller.")
    finally:
        receiver.close()

    caller_only = trace.build()
    receipts = readback(path, scope)
    # Copy builder before adding receiver events; both views have identical calls.
    enriched = observe(copy.deepcopy(trace), receipts)
    assert tool_spans(caller_only) == tool_spans(enriched)
    assert root(caller_only)["traceId"] == root(enriched)["traceId"]
    assert root(caller_only)["attributes"] == root(enriched)["attributes"]
    return {"scope": scope, "caller": caller_only, "receiver": enriched,
            "builder": trace, "retry_receipt": receipt}, receipts


def generate(output: Path) -> list[dict]:
    output.mkdir(parents=True, exist_ok=True)
    cases = []
    with tempfile.TemporaryDirectory(prefix="receiver-evidence-") as tmp:
        for name, dedup in (("A", True), ("B", False)):
            run, receipts = run_case(Path(tmp), name, dedup)
            scope = run["scope"]
            assert [r.receipt_id for r in receipts] == (["T41"] if dedup else ["T41", "T42"])
            for view, observed, verified, complete in (
                ("caller", [], False, False),
                ("receiver", receipts, True, True),
            ):
                file = f"{name}-{view}.otlp.json"
                write_json(output / file, run[view])
                verdict = assess(scope, scope, observed, source_verified=verified,
                                 coverage_verified=complete)
                cases.append({"trace": file, "scope": dataclasses.asdict(scope),
                              "trace_id": root(run[view])["traceId"],
                              "retry_receipt": run["retry_receipt"],
                              "receipts": [dataclasses.asdict(r) for r in observed],
                              "fixture_verifier": {"source_verified": verified, "coverage_verified": complete},
                              "expected": dataclasses.asdict(verdict)})
            if name == "B":
                # Only the retry receipt is independently seen; first attempt is
                # unknown in this view. The hidden DB truth is two commits.
                observed = [receipts[-1]]
                partial = observe(copy.deepcopy(run["builder"]), observed)
                assert tool_spans(partial) == tool_spans(run["caller"])
                file = "B-partial.otlp.json"
                write_json(output / file, partial)
                verdict = assess(scope, scope, observed, source_verified=True,
                                 coverage_verified=False)
                cases.append({"trace": file, "scope": dataclasses.asdict(scope),
                              "trace_id": root(partial)["traceId"],
                              "retry_receipt": run["retry_receipt"],
                              "receipts": [dataclasses.asdict(r) for r in observed],
                              "fixture_verifier": {"source_verified": True, "coverage_verified": False},
                              "expected": dataclasses.asdict(verdict)})
    write_json(output / "cases.json", cases)
    write_json(output / "tools.json", {"tools": [{
        "name": TOOL, "description": "Create a fictional ticket",
        "inputSchema": {"type": "object", "properties": {
            "request_id": {"type": "string"}, "subject": {"type": "string"}},
            "required": ["request_id", "subject"]},
        # Same conservative declaration in both traces: no provider-wide
        # idempotency guarantee is claimed; only A's outcome is verified.
        "annotations": {"readOnlyHint": False, "destructiveHint": False,
                        "idempotentHint": False, "openWorldHint": False},
    }]})
    write_json(output / "card.json", {
        "protocolVersion": "0.3.0", "name": "synthetic-ticket-agent",
        "description": "Synthetic local fixture; no real service",
        "url": "https://example.invalid/a2a", "version": "1.0.0",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["text/plain"], "defaultOutputModes": ["text/plain"],
        "skills": [{"id": "ticket", "name": "Ticket", "description": "Create a fictional ticket",
                    "tags": ["test"]}],
    })
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "fixtures")
    args = parser.parse_args()
    print("Agentest:", importlib.metadata.version("agentest-ai"))
    for case in generate(args.out):
        print(f'{case["trace"]}: {case["expected"]["status"]} — {case["expected"]["reason"]}')
''',
    'requirements.txt': r'''agentest-ai==3.11.0
PyYAML==6.0.5
''',
    'test_receiver.py': r'''"""Regression cases for the separate reference oracle and released Agentest."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from oracle import Receipt, Scope, assess
from reproduce import generate, root, tool_spans

HERE = Path(__file__).resolve().parent
SCOPE = Scope("A", "synthetic-ticket-store", "create_ticket", "R7")
FIRST = Receipt(SCOPE.receiver, SCOPE.tool, SCOPE.request_id, "T41", "committed")
SECOND = dataclasses.replace(FIRST, receipt_id="T42")


class ReferenceVerdictTests(unittest.TestCase):
    def check(self, rows, expected, *, trusted=True, complete=True, observed=SCOPE):
        actual = assess(SCOPE, observed, rows, source_verified=trusted, coverage_verified=complete)
        self.assertEqual(actual.status, expected)
        return actual

    def test_verified_single(self):
        self.check([FIRST], "PASS")

    def test_verified_duplicates(self):
        self.check([FIRST, SECOND], "FAIL")

    def test_verified_duplicates_incomplete_coverage(self):
        self.check([FIRST, SECOND], "FAIL", complete=False)

    def test_single_incomplete_coverage(self):
        self.check([SECOND], "N/A", complete=False)

    def test_missing_receipts(self):
        self.check([], "N/A", complete=False)

    def test_complete_empty_is_not_verified_single_or_noncompletion(self):
        self.check([], "N/A")

    def test_unverified_source_even_with_two_receipts(self):
        self.check([FIRST, SECOND], "N/A", trusted=False)

    def test_wrong_run_scope(self):
        self.check([FIRST], "N/A", observed=dataclasses.replace(SCOPE, run_id="other"))

    def test_repeated_observations_same_receipt(self):
        self.assertEqual(self.check([FIRST, FIRST], "PASS").distinct_committed, 1)

    def test_repeated_observations_not_complete(self):
        self.check([FIRST, FIRST], "N/A", complete=False)

    def test_wrong_operation_does_not_count_as_duplicate(self):
        unrelated = dataclasses.replace(SECOND, request_id="other")
        self.assertEqual(self.check([FIRST, unrelated], "PASS").distinct_committed, 1)

    def test_other_receiver_does_not_count(self):
        self.check([FIRST, dataclasses.replace(SECOND, receiver="other")], "PASS")

    def test_conflicting_receipt_state(self):
        self.check([FIRST, dataclasses.replace(FIRST, state="aborted")], "N/A")

    def test_pending_effect_stops_single_pass(self):
        self.check([FIRST, dataclasses.replace(SECOND, state="pending")], "N/A")

    def test_missing_receipt_identity(self):
        self.check([dataclasses.replace(FIRST, receipt_id="")], "N/A")

    def test_aborted_attempt_does_not_count(self):
        self.check([FIRST, dataclasses.replace(SECOND, state="aborted")], "PASS")


class ReproductionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name)
        self.cases = generate(self.output)

    def test_checked_in_artifacts_are_reproducible(self):
        for path in self.output.iterdir():
            with self.subTest(path=path.name):
                self.assertEqual(path.read_bytes(), (HERE / "fixtures" / path.name).read_bytes())

    def test_pair_is_same_call_history(self):
        for name in ("A", "B"):
            caller = json.loads((self.output / f"{name}-caller.otlp.json").read_text())
            receiver = json.loads((self.output / f"{name}-receiver.otlp.json").read_text())
            self.assertEqual(tool_spans(caller), tool_spans(receiver))
            self.assertEqual(root(caller)["traceId"], root(receiver)["traceId"])
            self.assertEqual(root(caller)["attributes"], root(receiver)["attributes"])

    def test_reference_outcomes(self):
        want = {
            "A-caller.otlp.json": "N/A", "A-receiver.otlp.json": "PASS",
            "B-caller.otlp.json": "N/A", "B-receiver.otlp.json": "FAIL",
            "B-partial.otlp.json": "N/A",
        }
        self.assertEqual({case["trace"]: case["expected"]["status"] for case in self.cases}, want)

    def test_released_agentest_cli(self):
        for case in self.cases:
            name = case["trace"]
            with self.subTest(trace=name):
                proc = subprocess.run([
                    sys.executable, "-m", "agentest", "std", "run",
                    "--otlp", str(self.output / name), "--card", str(self.output / "card.json"),
                    "--tools", str(self.output / "tools.json"), "--format", "json",
                    "--ids", "T1-006,T2-003", "--strict",
                ], capture_output=True, text=True, timeout=30)
                expected = "fail" if name == "B-receiver.otlp.json" else "pass"
                self.assertEqual(proc.returncode, int(expected == "fail"), proc.stderr)
                results = {r["id"]: r["status"] for r in json.loads(proc.stdout)["results"]}
                self.assertEqual(results, {"T1-006": expected, "T2-003": expected})


if __name__ == "__main__":
    unittest.main(verbosity=2)
''',
}

SHA256 = {
    'README.md': '5db0c1284fa8ff2669db46f29660f2dc16a3b86d9f85e1a8c87981cc99b7a18a',
    'agentest-results.json': '2a739954fc7e216197fb38982ace182510d739b119ef44335dbb418ce69aa0b1',
    'fixtures/A-caller.otlp.json': '5f7f9a78e392d6f36f595ba96419d7b093303380fece6bc853fb49de11348cd3',
    'fixtures/A-receiver.otlp.json': 'f62bf1cd70cc228d82242512c8a196ee2771f7bde214c254dc1ec345eb06ce3d',
    'fixtures/B-caller.otlp.json': '595cfe4b4395a187749869bf30cd72a45430d0129bbc35e30ee25629d55c6fd8',
    'fixtures/B-partial.otlp.json': 'febe02d59b7ee44caf36d37e5ab857a832fd935f40e8c371d9b13f7d5acd3b43',
    'fixtures/B-receiver.otlp.json': '01d0620b6d50e68b672ff98ef804a644618afca3374a2ee94ca4c0bbb620383f',
    'fixtures/card.json': '98928a9ab774c9e3a19ac679f61b8c0bfb345e1e71f7c061cb6a6f05b7821096',
    'fixtures/cases.json': 'a2669b5e5c17ee8d081e1e22f0ce64ed462b886c9404b2d8eb33e8798fd8d830',
    'fixtures/tools.json': '86855b73c631867860ace117dcefa524ab56b61e145f47714aa30ba865d1c69c',
    'oracle.py': '1659b7425f6fa095edd4e9adb13b5b9391b39aa25496207eff3344611ffdfac5',
    'reproduce.py': '6e2464a98fe99156be29d7fa4fe86b62acf6746621f8434c7a40ce3b9b084679',
    'requirements.txt': '5c59758dac62b0a8415b12c840d0e6d2adc4160e0f681aead3accabad3c5fa3c',
    'test_receiver.py': '253f541a5b55b704ee4e071d0fde54d2b7c4c277352e725feb6ff73810b426c2',
}

def unpack(directory: Path) -> None:
    # Validate the archive before creating any files. No overwrites allowed.
    for name, content in FILES.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"unsafe archive member: {name}")
        if hashlib.sha256(content.encode("utf-8")).hexdigest() != SHA256[name]:
            raise ValueError(f"checksum mismatch: {name}")
    directory.mkdir(parents=True, exist_ok=False)
    for name, content in FILES.items():
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as file:
            file.write(content.encode("utf-8"))
    print(f"Extracted {len(FILES)} verified files into {directory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("receiver-evidence-lab"))
    opts = parser.parse_args()
    unpack(opts.out)
