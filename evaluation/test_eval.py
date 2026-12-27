import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from evaluation.run import agent, judge, judge_input, score, report
from evaluation.import_cases import convert

URL = "https://example.org/solar"
DOC = dict(url=URL, title="Solar", text="The pilot opened in May.")
CASE = dict(id="1", generator="gpt-4o-mini", question="When did the solar pilot open?",
            reference="An unverified reference", provenance="unverified", status="ok",
            answer="The pilot opened in May [1].", citations=[DOC], expected_urls=[URL],
            trace=[dict(tool="citation_retriever", passages=[DOC,DOC])])


class Checks(unittest.TestCase):
    def test_import(self):
        cases = convert("**1. Query:** A?\n**Desired Output:** B\n**Referenced Articles:** 47488, 47487\n### Next",
                        [{"Unnamed: 0": "47488", "url": URL}, {"Unnamed: 0": "47487", "url": URL+"2"}])
        self.assertEqual(cases[0]["expected_urls"], [URL, URL+"2"])
        self.assertEqual(cases[0]["provenance"], "unverified")

    def test_archive_format(self):
        rows = convert("**26. Query:** Q?\n**Desired Output:** A\n**Referenced Articles:** 42 (source note)", [{"": "42", "url": URL}])
        self.assertEqual(rows[0]["article_ids"], ["42"])
        self.assertEqual(rows[0]["question"], "Q?")

    def test_missing_mapping(self):
        with self.assertRaises(KeyError):
            convert("1. Query: A?\nDesired Output: B\nReferenced Article IDs: 91", [])

    def test_article_level(self):
        other = dict(DOC,url=URL+"2")
        row = dict(CASE,trace=[dict(passages=[other,other]),*CASE["trace"]])
        result = score(row)
        self.assertEqual(result["precision"], .5)
        self.assertEqual(result["reciprocal_rank"], .5)
        self.assertEqual(result["recall"], 1)
        self.assertEqual(result["unique_articles_at_5"], 2)

    def test_no_evidence(self):
        result = score(dict(CASE,trace=[],answer="No evidence"))
        self.assertEqual(result["f1"], 0)
        self.assertIsNone(result["citation_id_validity"])

    def test_invalid_id(self):
        self.assertEqual(score(dict(CASE,answer="[1] [9]"))["citation_id_validity"], .5)

    def test_blind(self):
        data = judge_input(CASE)
        self.assertIsNone(data["reference"])
        self.assertNotIn("generator", data)
        self.assertEqual(data["sources"][0]["passages"][0], DOC["text"])

    def test_judge(self):
        client = Mock()
        with self.assertRaises(ValueError):
            judge(client,"gpt-4o-mini",CASE)
        client.converse.assert_not_called()
        for quote in ["fabricated", DOC["text"]]:
            data = dict(claims=[dict(claim="May",source=1,quote=quote,verdict="supported")])
            client.converse.return_value = dict(stopReason="end_turn",
                output=dict(message=dict(content=[dict(text=json.dumps(data))])))
            if quote == "fabricated":
                with self.assertRaises(ValueError):
                    judge(client,"amazon.nova-test",CASE)
            else:
                self.assertIsNone(judge(client,"amazon.nova-test",CASE)["complete"])

    def test_trace_isolation(self):
        def invoke(_):
            tracker = agent._get_tracker()
            tracker.record("summarizer","solar",[SimpleNamespace(metadata=DOC,page_content=DOC["text"])])
            return {"messages":[SimpleNamespace(content=CASE["answer"])]}
        pipeline = Mock()
        pipeline.invoke.side_effect = invoke
        trace = []
        result = agent.answer_question(pipeline,"solar",trace=trace)
        self.assertNotIn("trace",result)
        agent.answer_question(pipeline,"solar")
        self.assertEqual(len(trace),1)
        self.assertIsNone(agent._citation_ctx.get())

    def test_mixed_runs(self):
        with self.assertRaises(ValueError):
            report([CASE,dict(CASE,index_version="other")], Path("unused"))

    def test_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"report"
            report([CASE,dict(CASE,id="2",status="error"),dict(CASE,id="3",status="blocked")],out,fixture=True)
            summary = json.loads((out/"report.json").read_text())["summary"]
            self.assertEqual(summary["metrics"]["f1"]["n"],1)
            self.assertEqual(summary["articles_shared_across_questions"],1)
            self.assertEqual(summary["statuses"]["error"],1)
