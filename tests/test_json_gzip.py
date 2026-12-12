"""大 JSON 响应按 Accept-Encoding 压缩；小响应与不支持 gzip 的客户端保持原样。"""
import gzip
import io
import json
import unittest

from zezong.seal_mobile_server import SealMobileHandler


class _Fake:
    def __init__(self, accept: str) -> None:
        self.headers = {"Accept-Encoding": accept}
        self.sent: dict = {}
        self.wfile = io.BytesIO()
        self.code = 0

    def send_response(self, code: int) -> None:
        self.code = code

    def send_header(self, k: str, v: str) -> None:
        self.sent[k] = v

    def end_headers(self) -> None:
        pass

    _should_gzip = SealMobileHandler._should_gzip


class JsonGzipTest(unittest.TestCase):
    def _call(self, accept: str, obj: dict) -> _Fake:
        f = _Fake(accept)
        SealMobileHandler._json(f, 200, obj)
        return f

    def test_big_json_is_gzipped_and_roundtrips(self) -> None:
        obj = {"ok": True, "rows": [{"doc_no": f"XSDD{i:08d}", "partner_name": "武汉康思亿电子"} for i in range(500)]}
        f = self._call("gzip, deflate", obj)
        self.assertEqual(f.sent.get("Content-Encoding"), "gzip")
        body = f.wfile.getvalue()
        self.assertEqual(int(f.sent["Content-Length"]), len(body))
        self.assertEqual(json.loads(gzip.decompress(body).decode("utf-8")), obj)

    def test_small_json_not_compressed(self) -> None:
        f = self._call("gzip", {"ok": True})
        self.assertNotIn("Content-Encoding", f.sent)
        self.assertEqual(json.loads(f.wfile.getvalue().decode("utf-8")), {"ok": True})

    def test_no_accept_encoding_not_compressed(self) -> None:
        obj = {"ok": True, "rows": [{"doc_no": f"XSDD{i:08d}"} for i in range(500)]}
        f = self._call("", obj)
        self.assertNotIn("Content-Encoding", f.sent)
        self.assertEqual(json.loads(f.wfile.getvalue().decode("utf-8")), obj)


if __name__ == "__main__":
    unittest.main()
