import io
import json
from types import SimpleNamespace
import unittest

from workflow import (
    DESTINATION,
    EXAMPLES,
    INSTRUCTION,
    SAMPLE_VALUES,
    LocalSimulator,
    prepare_translation,
    restore_translation,
    run_workflow,
)


def example(name):
    return (EXAMPLES / name).read_text(encoding="utf-8").removesuffix("\n")


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.source = example("source.txt")
        self.reply = example("mock-response.txt")
        self.simulator = LocalSimulator(self.reply)
        self.output = io.StringIO()

    def run_sample(self, answer):
        return run_workflow(
            self.source, SAMPLE_VALUES, self.simulator, io.StringIO(answer), self.output
        )

    def test_preview_is_the_only_payload_and_matches_approved_bytes(self):
        self.assertEqual(self.run_sample("send\n"), 0)
        shown = self.output.getvalue()
        preview = shown.split("passed to the simulator)\n", 1)[1].split(
            "\n\nType send", 1
        )[0]
        self.assertEqual(self.simulator.requests, [preview.encode("utf-8")])
        request = json.loads(self.simulator.requests[0])
        self.assertEqual(set(request), {"destination", "system", "text"})
        self.assertEqual(request["destination"], DESTINATION)
        self.assertEqual(request["system"], INSTRUCTION)
        self.assertEqual(
            request["text"],
            "Hello,\n\nPlease confirm the booking for reference ⟦P001⟧.\n"
            "The quoted total is ⟦P002⟧.\n\nThank you.",
        )
        for value in SAMPLE_VALUES:
            self.assertNotIn(value, preview)

    def test_restored_output_matches_fixture_including_paragraph_breaks(self):
        self.assertEqual(self.run_sample("send\n"), 0)
        result = self.output.getvalue().split("Translation (restored locally)\n", 1)[1]
        self.assertEqual(result, example("expected-output.txt") + "\n")

    def test_preview_is_available_before_confirmation_is_read(self):
        def approve_after_review():
            self.assertEqual(self.simulator.requests, [])
            self.assertIn("Request preview", self.output.getvalue())
            self.assertIn("Type send to approve", self.output.getvalue())
            return "send\n"

        answers = SimpleNamespace(readline=approve_after_review)
        result = run_workflow(
            self.source, SAMPLE_VALUES, self.simulator, answers, self.output
        )
        self.assertEqual(result, 0)
        self.assertEqual(len(self.simulator.requests), 1)

    def test_cancel_and_eof_send_nothing(self):
        for answer in ("\n", "", "no\n", "Send\n", " send\n"):
            with self.subTest(answer=answer):
                self.assertEqual(self.run_sample(answer), 0)
        self.assertEqual(self.simulator.requests, [])
        self.assertNotIn("Translation (restored locally)", self.output.getvalue())
        self.assertIn("Canceled. Simulator calls: 0.", self.output.getvalue())

    def test_repeated_values_are_all_hidden_and_restored_after_reordering(self):
        prepared = prepare_translation("REF-7824 then REF-7824", ("REF-7824",))
        request = json.loads(prepared.payload)
        self.assertEqual(request["text"], "⟦P001⟧ then ⟦P002⟧")
        self.assertEqual(
            restore_translation("⟦P002⟧ / ⟦P001⟧", prepared.replacements),
            "REF-7824 / REF-7824",
        )

    def test_overlapping_ranges_leave_no_unmasked_tail(self):
        prepared = prepare_translation("Order QWERTY", ("QWER", "ERTY"))
        self.assertEqual(json.loads(prepared.payload)["text"], "Order ⟦P001⟧")
        self.assertEqual(prepared.replacements, {"⟦P001⟧": "QWERTY"})

    def test_zero_protected_values_preserves_text(self):
        prepared = prepare_translation("Hello\n\nWorld.", ())
        self.assertEqual(json.loads(prepared.payload)["text"], "Hello\n\nWorld.")
        self.assertEqual(restore_translation("こんにちは\n\n世界。", {}), "こんにちは\n\n世界。")

    def test_invalid_reply_withholds_the_result(self):
        for reply in (
            "⟦P001⟧",
            "⟦P001⟧ ⟦P001⟧ ⟦P002⟧",
            "⟦P001⟧ ⟦P002⟧ ⟦P999⟧",
            "⟦P001⟧ ⟦P002⟧ ⟦P?",
        ):
            with self.subTest(reply=reply):
                simulator = LocalSimulator(reply)
                output = io.StringIO()
                self.assertEqual(
                    run_workflow(
                        self.source, SAMPLE_VALUES, simulator, io.StringIO("send\n"), output
                    ),
                    1,
                )
                self.assertEqual(len(simulator.requests), 1)
                self.assertIn("Translation withheld.", output.getvalue())
                self.assertNotIn("Translation (restored locally)", output.getvalue())

    def test_invalid_input_never_reaches_simulator(self):
        for source, values in (
            ("⟦P001⟧", ()),
            ("Hello", ("missing",)),
            ("Hello", ("",)),
            ("The receipt says simulator.", ("simulator",)),
        ):
            with self.subTest(source=source, values=values):
                with self.assertRaises(ValueError):
                    run_workflow(
                        source, values, self.simulator, io.StringIO("send\n"), self.output
                    )
        self.assertEqual(self.simulator.requests, [])
