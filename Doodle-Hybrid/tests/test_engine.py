import json
import unittest
from unittest.mock import patch

from doodle_hybrid import Engine, Evidence, InvalidReview, Result
from doodle_hybrid.engine import CHAT, DEFAULT_NV, EMBED, MAX_AGE, post, ModelError

T = 1800000000


def row(label, allowed=True, cloud=True, at=T):
    return Evidence(label, at, label, allowed, cloud)


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.now = T
        self.engine = Engine(transport=self.transport, clock=lambda: self.now,
                             monotonic=lambda: self.now)
        self.rows = [row("Family recipe"), row("Family private", cloud=False),
                     row("Family blocked", allowed=False), row("Family expired", at=T-MAX_AGE)]
        self.answer = dict(summary="You viewed the recipe.", evidence=["e1"],
                           suggestion="Review ingredients.")

    def transport(self, url, data, key=""):
        self.calls.append((url, data, key))
        if url == EMBED:
            return {"embeddings": [[1., 0.]]*len(json.loads(data)["input"])}
        message = dict(content=json.dumps(self.answer))
        return {"message": message, "choices": [{"message": message}]}

    def preview(self, **kwargs):
        args = dict(provider="nvidia", model=DEFAULT_NV, cloud_enabled=True)
        args.update(kwargs)
        return self.engine.preview("family", self.rows, **args)

    def confirm(self, plan, **kwargs):
        defaults = dict(still_allowed=lambda _: True, get_key=lambda _: "fake-key")
        defaults.update(kwargs)
        return self.engine.confirm(plan.nonce, **defaults)

    def test_no_network_default(self):
        r = self.engine.retrieve("family", self.rows)
        self.assertEqual(len(r.hits), 2)
        self.assertFalse(self.calls)

    def test_cloud_denied_by_default(self):
        with self.assertRaises(InvalidReview):
            self.preview(cloud_enabled=False)
        self.assertFalse(self.calls)

    def test_expired_future_and_suspicious_filtered(self):
        rows = [row("gift", at=T+2), row("gift", at=T-MAX_AGE), row("gift password"),
                row("gift https://example.org"), row("gift /home/name"), Evidence("a", T, "gift")]
        self.assertFalse(self.engine.retrieve("gift", rows).hits)

    def test_unseen_unicode_topic(self):
        self.assertEqual(len(self.engine.retrieve("संगीत", [row("संगीत अभ्यास")]).hits), 1)

    def test_no_match_no_review(self):
        self.rows = [row("unrelated")]
        self.assertIsInstance(self.preview(), Result)
        self.assertFalse(self.calls)

    def test_minilm_stays_local_and_cloud_packet_is_minimal(self):
        p = self.preview(semantic=True)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][0], EMBED)
        self.assertEqual(self.calls[0][2], "")
        self.assertEqual(json.loads(self.calls[0][1])["keep_alive"], 0)
        self.assertEqual(p.fallback.retrieval, "local-minilm")
        for word in (b"expired", b"private", b"blocked", b"fake-key", b"embeddings"):
            self.assertNotIn(word, p.payload)
            self.assertNotIn(word, self.calls[0][1])
        r = self.confirm(p)
        self.assertEqual(r.source, "nvidia")
        self.assertEqual(self.calls[1], (CHAT["nvidia"], p.payload, "fake-key"))

    def test_mock_semantic_match_without_keywords(self):
        self.engine.send = lambda *_: {"embeddings": [[1, 0], [0, 1], [.95, .05]]}
        r = self.engine.retrieve("drawing", [row("piano"), row("sketch")], semantic=True)
        self.assertEqual([h.label for h in r.hits], ["sketch"])

    def test_bounded_batch(self):
        r = self.engine.retrieve("book", [row(f"book {i}") for i in range(200)], semantic=True)
        self.assertEqual(len(json.loads(self.calls[0][1])["input"]), 13)
        self.assertEqual(len(r.hits), 4)

    def test_missing_and_broken_embeddings(self):
        for bad in ([], [[0, 0]]*3, [[float("nan")]]*3, [[1], [1, 0], [2]]):
            self.engine.send = lambda *_: {"embeddings": bad}
            r = self.engine.retrieve("family", self.rows, semantic=True)
            self.assertEqual(r.retrieval, "lexical")
            self.assertTrue(r.warning)
            self.assertEqual(len(r.hits), 2)

    def test_chat_key_never_given_to_ollama(self):
        p = self.preview(provider="ollama", model="local:1b")
        r = self.confirm(p, get_key=lambda _: self.fail("Key requested"))
        self.assertEqual(r.source, "ollama")
        self.assertEqual(self.calls[0][2], "")

    def test_ollama_cloud_tag_rejected(self):
        with self.assertRaises(ValueError):
            self.preview(provider="ollama", model="demo:cloud")

    def test_cannot_confirm_twice(self):
        p = self.preview(provider="openrouter")
        self.assertEqual(self.confirm(p).source, "openrouter")
        with self.assertRaises(InvalidReview):
            self.confirm(p)
        self.assertEqual(len(self.calls), 1)

    def test_new_preview_and_cancellation(self):
        p = self.preview()
        self.preview()
        with self.assertRaises(InvalidReview):
            self.confirm(p)
        p = self.preview()
        self.engine.invalidate()
        with self.assertRaises(InvalidReview):
            self.confirm(p)
        self.assertFalse(self.calls)

    def test_expiration_while_pending(self):
        p = self.preview()
        self.now += 90
        with self.assertRaises(InvalidReview):
            self.confirm(p)
        self.assertFalse(self.calls)

    def test_evidence_ages_out(self):
        self.rows = [row("family", at=T-MAX_AGE+1)]
        p = self.preview()
        self.now += 2
        with self.assertRaises(InvalidReview):
            self.confirm(p)

    def test_permission_change_during_key_read(self):
        p = self.preview()
        with self.assertRaises(InvalidReview):
            self.confirm(p, get_key=lambda _: self.engine.invalidate())
        self.assertFalse(self.calls)

    def test_cancel_during_network(self):
        def cancel(*args):
            self.engine.invalidate()
            return self.transport(*args)
        self.engine.send = cancel
        with self.assertRaises(InvalidReview):
            self.confirm(self.preview())

    def test_invalid_evidence_and_schema(self):
        for a in (dict(summary="Claim", evidence=["xyz"]), dict(summary="Claim", evidence=[]),
                  dict(summary="Claim", evidence=["e1"], action="open"), {}):
            self.answer = a
            r = self.confirm(self.preview())
            self.assertFalse(r.summary)
            self.assertTrue(r.warning)

    def test_timeout_no_provider_switch(self):
        def timeout(*args):
            self.calls.append(args)
            raise TimeoutError
        self.engine.send = timeout
        self.assertEqual(self.confirm(self.preview()).source, "local")
        self.assertEqual(len(self.calls), 1)

    def test_direct_nvidia_configuration(self):
        plan = self.preview()
        self.assertEqual(plan.endpoint, "https://integrate.api.nvidia.com/v1/chat/completions")
        request = json.loads(plan.payload)
        self.assertEqual(request["model"], "nvidia/nemotron-3.5-lightning-30b-a3b")
        self.assertFalse(request["chat_template_kwargs"]["enable_thinking"])

    def test_http_authorization_scoped_by_destination(self):
        with patch("http.client.HTTPConnection") as connection:
            reply = connection.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b"{}"
            post(EMBED, b"{}", "fake-key")
            self.assertNotIn("Authorization", connection.return_value.request.call_args.args[3])
        with patch("http.client.HTTPSConnection") as connection:
            reply = connection.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b"{}"
            post(CHAT["nvidia"], b"{}", "fake-key")
            self.assertEqual(connection.return_value.request.call_args.args[3]["Authorization"],
                             "Bearer fake-key")

    def test_refuse_redirects_and_unknown_origins(self):
        with self.assertRaises(ModelError):
            post("https://example.org", b"{}","test")
        with patch("http.client.HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value.status = 307
            with self.assertRaises(ModelError):
                post(CHAT["nvidia"], b"{}", "test")
            self.assertEqual(conn.return_value.request.call_count, 1)
