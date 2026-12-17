from __future__ import annotations

import contextlib
import concurrent.futures
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from personal_ai_os.audit import audit_store
from personal_ai_os.cli import main as cli_main
from personal_ai_os.config import load_settings
from personal_ai_os.context import build_context_pack
from personal_ai_os.errors import IntegrityError, ProviderError, SecurityError
from personal_ai_os.importers import import_file
from personal_ai_os.models import RawEvent
from personal_ai_os.pipeline import rebuild_profile, run_pipeline, summarize_pending
from personal_ai_os.pipeline import provider_from_settings
from personal_ai_os.policy import RiskInput, assess_change
from personal_ai_os.search import SearchIndex
from personal_ai_os.security import assert_cloud_allowed
from personal_ai_os.storage import DataStore
from personal_ai_os.summary import HeuristicProvider


def event(
    source_record_id: str,
    content: str,
    *,
    actor: str = "user",
    conversation_id: str = "conversation-1",
    sensitivity: str = "private",
    consent: str = "local-only",
) -> RawEvent:
    return RawEvent.create(
        source="test:fixture.json",
        source_record_id=source_record_id,
        conversation_id=conversation_id,
        occurred_at="2026-01-01T00:00:00Z",
        captured_at="2026-01-01T01:00:00Z",
        actor=actor,
        content=content,
        sensitivity=sensitivity,
        consent=consent,
    )


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.store = DataStore(self.root / "data")
        self.store.initialize()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_append_is_idempotent_and_chain_is_valid(self) -> None:
        first = self.store.append_raw([event("m1", "I prefer local-first tools.")])
        duplicate = self.store.append_raw([event("m1", "I prefer local-first tools.")])
        self.assertEqual((first.added, first.duplicates), (1, 0))
        self.assertEqual((duplicate.added, duplicate.duplicates), (0, 1))
        self.assertEqual(self.store.verify()["raw_count"], 1)

    def test_reused_source_id_with_changed_content_is_rejected(self) -> None:
        self.store.append_raw([event("m1", "Original")])
        with self.assertRaises(IntegrityError):
            self.store.append_raw([event("m1", "Edited without a new source ID")])

    def test_batch_conflict_does_not_partially_append(self) -> None:
        self.store.append_raw([event("m1", "Original")])
        with self.assertRaises(IntegrityError):
            self.store.append_raw(
                [
                    event("m2", "This must not be appended"),
                    event("m1", "Conflicting edit"),
                ]
            )
        self.assertEqual(
            [item.source_record_id for item in self.store.iter_raw()], ["m1"]
        )

    def test_raw_content_is_preserved_and_direct_secret_is_rejected(self) -> None:
        exact = "  leading and trailing whitespace  \n"
        self.store.append_raw([event("m1", exact)])
        self.assertEqual(next(self.store.iter_raw()).content, exact)
        with self.assertRaises(SecurityError):
            self.store.append_raw([event("m2", "ghp_" + ("A" * 30))])

    def test_tampering_is_detected(self) -> None:
        self.store.append_raw([event("m1", "Protected original")])
        text = self.store.raw_path.read_text(encoding="utf-8")
        self.store.raw_path.write_text(
            text.replace("Protected original", "Tampered original"), encoding="utf-8"
        )
        with self.assertRaises(IntegrityError):
            self.store.verify()

    def test_import_manifest_requires_existing_raw_events(self) -> None:
        with self.assertRaises(IntegrityError):
            self.store.record_import(
                source_sha256="a" * 64,
                source_file_name="export.json",
                provider="generic",
                raw_event_ids=["raw_missing"],
            )

    def test_concurrent_writers_are_serialized(self) -> None:
        values = [event(f"m{index}", f"message {index}") for index in range(10)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            results = list(
                executor.map(lambda item: self.store.append_raw([item]), values)
            )
        self.assertEqual(sum(result.added for result in results), 10)
        self.assertEqual(self.store.verify()["raw_count"], 10)

    def test_analysis_failure_does_not_change_raw_log(self) -> None:
        class FailingProvider:
            name = "failing"
            model = "test"
            is_cloud = False

            def analyze(self, events):
                raise ProviderError("expected failure")

        self.store.append_raw([event("m1", "Preserve me")])
        before = self.store.raw_path.read_bytes()
        with self.assertRaises(ProviderError):
            summarize_pending(self.store, FailingProvider())
        self.assertEqual(self.store.raw_path.read_bytes(), before)
        self.assertEqual(list(self.store.iter_derived()), [])

    def test_derived_records_keep_raw_provenance(self) -> None:
        self.store.append_raw(
            [
                event("m1", "I prefer local-first tools and decided to use Markdown."),
                event("m2", "Use Markdown first.", actor="assistant"),
            ]
        )
        result = summarize_pending(self.store, HeuristicProvider())
        self.assertEqual(result.added, 1)
        record = next(self.store.iter_derived())
        self.assertEqual(len(record.raw_event_ids), 2)
        self.assertTrue(record.preferences)
        self.assertTrue(record.decisions)
        decision_claim = next(
            claim for claim in record.claims if claim["category"] == "decision"
        )
        self.assertEqual(decision_claim["provenance"], "explicit")
        self.assertEqual(decision_claim["state"], "confirmed")
        self.assertEqual(len(decision_claim["source_event_ids"]), 1)
        self.assertIn(decision_claim["source_event_ids"][0], record.raw_event_ids)
        self.assertTrue(audit_store(self.store)["ok"])

    def test_preference_word_does_not_become_a_decision(self) -> None:
        self.store.append_raw(
            [
                event("m1", "I prefer reversible decisions."),
                event("m2", "Decision: use Markdown."),
                event("m3", "Maybe use cloud later.", actor="assistant"),
            ]
        )
        summarize_pending(self.store, HeuristicProvider())
        record = next(self.store.iter_derived())
        self.assertEqual(record.decisions, ["Decision: use Markdown."])
        self.assertEqual(record.preferences, ["I prefer reversible decisions."])


class ImporterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_json(self, name: str, value: object) -> Path:
        path = self.root / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return path

    def test_chatgpt_mapping_export(self) -> None:
        path = self.write_json(
            "chatgpt.json",
            [
                {
                    "id": "c1",
                    "title": "Plan",
                    "mapping": {
                        "n1": {
                            "message": {
                                "id": "m1",
                                "author": {"role": "user"},
                                "create_time": 1,
                                "content": {"parts": ["Hello"]},
                            }
                        },
                        "n2": {
                            "message": {
                                "id": "m2",
                                "author": {"role": "assistant"},
                                "create_time": 2,
                                "content": {"parts": ["Hi"]},
                            }
                        },
                    },
                }
            ],
        )
        before = path.read_bytes()
        result = import_file(path, provider="chatgpt")
        self.assertEqual([item.actor for item in result.events], ["user", "assistant"])
        self.assertEqual(path.read_bytes(), before)

    def test_claude_export(self) -> None:
        path = self.write_json(
            "claude.json",
            [
                {
                    "uuid": "c1",
                    "name": "Review",
                    "chat_messages": [
                        {
                            "uuid": "m1",
                            "sender": "human",
                            "text": "Review this",
                            "created_at": "2026-01-01T00:00:00Z",
                        },
                        {
                            "uuid": "m2",
                            "sender": "assistant",
                            "text": "Reviewed",
                            "created_at": "2026-01-01T00:01:00Z",
                        },
                    ],
                }
            ],
        )
        result = import_file(path, provider="claude")
        self.assertEqual(len(result.events), 2)
        self.assertEqual(result.events[0].conversation_id, "c1")

    def test_auto_detect_and_generic_jsonl(self) -> None:
        path = self.root / "generic.jsonl"
        path.write_text(
            json.dumps(
                {
                    "id": "m1",
                    "role": "user",
                    "content": "one",
                    "timestamp": "2026-01-01T00:00:00Z",
                }
            )
            + "\n"
            + json.dumps(
                {
                    "id": "m2",
                    "role": "assistant",
                    "content": "two",
                    "timestamp": "2026-01-01T00:01:00Z",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        result = import_file(path)
        self.assertEqual(len(result.events), 2)

    def test_auto_detects_wrapped_provider_exports(self) -> None:
        chatgpt = self.write_json(
            "wrapped-chatgpt.json",
            {
                "conversations": [
                    {
                        "id": "c1",
                        "mapping": {
                            "n1": {
                                "message": {
                                    "id": "m1",
                                    "author": {"role": "user"},
                                    "create_time": 1,
                                    "content": {"parts": ["wrapped"]},
                                }
                            }
                        },
                    }
                ]
            },
        )
        claude = self.write_json(
            "wrapped-claude.json",
            {
                "conversations": [
                    {
                        "uuid": "c2",
                        "chat_messages": [
                            {
                                "uuid": "m2",
                                "sender": "human",
                                "text": "wrapped",
                                "created_at": "2026-01-01T00:00:00Z",
                            }
                        ],
                    }
                ]
            },
        )
        self.assertEqual(import_file(chatgpt).events[0].source_record_id, "m1")
        self.assertEqual(import_file(claude).events[0].source_record_id, "m2")

    def test_source_checksum_and_event_type_are_recorded(self) -> None:
        path = self.write_json(
            "decision.json",
            {
                "conversation_id": "c1",
                "messages": [
                    {
                        "id": "m1",
                        "role": "user",
                        "content": "Decision: use local storage.",
                    }
                ],
            },
        )
        imported = import_file(path)
        self.assertEqual(imported.events[0].event_type, "decision")
        self.assertEqual(len(imported.source_sha256), 64)
        self.assertEqual(imported.provider, "generic")

    def test_explicit_event_type_and_tool_activity_are_preserved(self) -> None:
        path = self.write_json(
            "activity.json",
            {
                "conversation_id": "c1",
                "messages": [
                    {
                        "id": "m1",
                        "role": "user",
                        "content": "Candidate only",
                        "event_type": "decision",
                    },
                    {
                        "id": "m2",
                        "role": "tool",
                        "content": "Search completed",
                    },
                ],
            },
        )
        imported = import_file(path)
        self.assertEqual(
            [item.event_type for item in imported.events], ["decision", "activity"]
        )

    def test_later_full_export_adds_messages_without_changing_existing_events(
        self,
    ) -> None:
        first_path = self.write_json(
            "first.json",
            [
                {
                    "id": "c1",
                    "mapping": {
                        "n1": {
                            "message": {
                                "id": "m1",
                                "author": {"role": "user"},
                                "create_time": 1,
                                "content": {"parts": ["same"]},
                            }
                        }
                    },
                }
            ],
        )
        second_path = self.write_json(
            "later-renamed.json",
            [
                {
                    "id": "c1",
                    "mapping": {
                        "n1": {
                            "message": {
                                "id": "m1",
                                "author": {"role": "user"},
                                "create_time": 1,
                                "content": {"parts": ["same"]},
                            }
                        },
                        "n2": {
                            "message": {
                                "id": "m2",
                                "author": {"role": "assistant"},
                                "create_time": 2,
                                "content": {"parts": ["new"]},
                            }
                        },
                    },
                }
            ],
        )
        store = DataStore(self.root / "data")
        first = import_file(first_path)
        second = import_file(second_path)
        self.assertEqual(store.append_raw(first.events).added, 1)
        result = store.append_raw(second.events)
        self.assertEqual((result.added, result.duplicates), (1, 1))

    def test_secret_is_rejected_before_storage(self) -> None:
        path = self.write_json(
            "unsafe.json",
            {
                "messages": [
                    {"id": "m1", "role": "user", "content": "token ghp_" + ("A" * 30)}
                ]
            },
        )
        with self.assertRaises(SecurityError):
            import_file(path)


class SearchContextProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.store = DataStore(self.root / "data")
        self.store.append_raw(
            [
                event(
                    "public",
                    "Project Aurora uses local-first Markdown storage.",
                    sensitivity="public",
                ),
                event("private", "I prefer reversible project decisions."),
                event(
                    "restricted",
                    "Restricted medical context must stay local.",
                    sensitivity="restricted",
                ),
            ]
        )
        summarize_pending(self.store, HeuristicProvider())
        self.index = SearchIndex(self.store.index_path)
        self.index.rebuild(self.store)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_search_and_context_filter_restricted_data(self) -> None:
        results = self.index.search(
            "Restricted medical", allowed_sensitivity=("public", "private")
        )
        self.assertEqual(results, [])
        name, value, markdown = build_context_pack(
            self.index,
            query="project",
            provider="gpt",
            max_chars=500,
            allowed_sensitivity=("public", "private"),
        )
        self.assertTrue(name.startswith("gpt-project"))
        self.assertTrue(value["items"])
        self.assertNotIn("medical", markdown)
        self.assertLessEqual(sum(len(item["content"]) for item in value["items"]), 500)

    def test_profile_is_explicitly_hypothetical(self) -> None:
        count = rebuild_profile(self.store)
        self.assertGreater(count, 0)
        profile = json.loads(self.store.profile_json_path.read_text(encoding="utf-8"))
        self.assertEqual(profile["status"], "hypothesis-set")
        self.assertIn("not user-approved", profile["rule"])


class PolicyAndCloudTests(unittest.TestCase):
    def test_severity_rules(self) -> None:
        self.assertEqual(assess_change(RiskInput()).severity, "LOW")
        self.assertEqual(
            assess_change(RiskInput(reversible_internal_change=True)).severity, "MEDIUM"
        )
        self.assertEqual(
            assess_change(RiskInput(expands_external_send=True)).severity, "HIGH"
        )
        self.assertEqual(assess_change(RiskInput(data_loss=True)).severity, "CRITICAL")

    def test_cloud_requires_explicit_consent(self) -> None:
        with self.assertRaises(SecurityError):
            assert_cloud_allowed([event("m1", "local only")])
        assert_cloud_allowed([event("m2", "safe", consent="cloud-allowed")])
        with self.assertRaises(SecurityError):
            assert_cloud_allowed(
                [event("m3", "safe", sensitivity="restricted", consent="cloud-allowed")]
            )

    def test_remote_ollama_requires_cloud_setting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.toml"
            config.write_text(
                'data_root="data"\n[summary]\nprovider="ollama"\nollama_url="https://remote.invalid"\n'
                "[privacy]\nallow_cloud_processing=false\n",
                encoding="utf-8",
            )
            settings = load_settings(root, config)
            with self.assertRaises(SecurityError):
                provider_from_settings(settings)


class PipelineAndCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.vault = Path(self.temporary.name)
        (self.vault / "config").mkdir()
        self.source = self.vault / "export.json"
        self.source.write_text(
            json.dumps(
                {
                    "conversation_id": "c1",
                    "messages": [
                        {
                            "id": "m1",
                            "role": "user",
                            "content": "I prefer local-first project tools.",
                            "created_at": "2026-01-01T00:00:00Z",
                        },
                        {
                            "id": "m2",
                            "role": "assistant",
                            "content": "Use Markdown.",
                            "created_at": "2026-01-01T00:01:00Z",
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_pipeline_is_idempotent_and_complete(self) -> None:
        settings = load_settings(self.vault)
        first = run_pipeline(settings, self.source)
        second = run_pipeline(settings, self.source)
        self.assertTrue(first.audit["ok"])
        self.assertEqual(first.import_result.added, 2)
        self.assertEqual(first.summary_result.added, 1)
        self.assertEqual(first.import_manifest_result.added, 1)
        self.assertEqual(second.import_result.duplicates, 2)
        self.assertEqual(second.import_manifest_result.duplicates, 1)
        self.assertEqual(second.summary_result.added, 0)
        self.assertGreaterEqual(second.indexed_documents, 3)
        self.assertTrue((settings.data_root / "profile" / "profile.md").is_file())

    def test_cli_smoke(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cli_main(["--vault", str(self.vault), "init"])
            self.assertEqual(code, 0)
            code = cli_main(["--vault", str(self.vault), "pipeline", str(self.source)])
            self.assertEqual(code, 0)
            code = cli_main(["--vault", str(self.vault), "search", "local-first"])
            self.assertEqual(code, 0)
            code = cli_main(
                ["--vault", str(self.vault), "context", "project", "--provider", "gpt"]
            )
            self.assertEqual(code, 0)
            code = cli_main(["--vault", str(self.vault), "audit"])
            self.assertEqual(code, 0)
        self.assertIn('"ok": true', output.getvalue())


class DocumentationAndSchemaTests(unittest.TestCase):
    def test_personal_ai_os_docs_links_and_schemas(self) -> None:
        root = Path(__file__).resolve().parents[1]
        required = [
            root / "docs/personal-ai-os/README.md",
            root / "docs/personal-ai-os/architecture.md",
            root / "docs/personal-ai-os/privacy-and-security.md",
            root / "docs/personal-ai-os/data-decisions.md",
            root / "docs/personal-ai-os/operations.md",
            root / "docs/personal-ai-os/known-limitations.md",
            root / "wiki/entities/personal-ai-os.md",
            root / "wiki/procedures/personal-ai-os-development-roadmap.md",
            root / "wiki/questions/personal-ai-os-open-questions.md",
            root / "wiki/reports/2026-12-17-personal-ai-os-beta-qa.md",
        ]
        for path in required:
            self.assertTrue(path.is_file(), path)
        link_pattern = re.compile(r"\[\[([^\]|#]+)")
        for source in required[6:]:
            for target in link_pattern.findall(source.read_text(encoding="utf-8")):
                candidate = (source.parent / target).resolve()
                if candidate.suffix.lower() != ".md":
                    candidate = candidate.with_suffix(".md")
                self.assertTrue(candidate.is_file(), f"{source}: broken link {target}")
        for schema in (root / "schemas/personal-ai-os").glob("*.json"):
            value = json.loads(schema.read_text(encoding="utf-8"))
            self.assertEqual(
                value["$schema"], "https://json-schema.org/draft/2020-12/schema"
            )


if __name__ == "__main__":
    unittest.main()
