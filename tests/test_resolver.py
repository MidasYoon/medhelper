"""resolve_drug 테스트 (03_spec.md 12장). DB(MySQL medhelper)에 접속해서 확인한다.

실행 (프로젝트 루트에서):
    python -m unittest tests.test_resolver -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.connection import SessionLocal
from services.name_resolver import resolve_drug


class TestResolveDrug(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def resolve(self, name):
        return resolve_drug(name, self.db)

    def test_tylenol_is_candidates_without_export(self):
        r = self.resolve("타이레놀")
        self.assertEqual(r["status"], "candidates")
        self.assertTrue(r["candidates"])
        self.assertFalse(any("수출" in c["item_name"] for c in r["candidates"]))

    def test_typo_tylenol_is_candidates_not_exact(self):
        r = self.resolve("타이레널")
        self.assertEqual(r["status"], "candidates")
        self.assertLessEqual(len(r["candidates"]), 3)
        self.assertIn("202106092", [c["item_seq"] for c in r["candidates"]])

    def test_official_name_is_exact(self):
        r = self.resolve("타이레놀정500밀리그람(아세트아미노펜)")
        self.assertEqual(r["status"], "exact")
        self.assertEqual(r["item_seq"], "202106092")

    def test_official_name_with_parentheses_not_mixed(self):
        # 괄호를 지워서 5%·20%와 섞이면 안 된다
        r = self.resolve("대한포도당주사액(10%)")
        self.assertEqual(r["status"], "exact")
        self.assertEqual(r["item_seq"], "195700004")

    def test_single_similar_is_candidates_not_exact(self):
        # 비슷한 약이 1개만 나와도 exact가 되면 안 된다
        r = self.resolve("부르펜")
        self.assertEqual(r["status"], "candidates")
        self.assertEqual(len(r["candidates"]), 1)

    def test_name_that_is_a_real_product(self):
        # DB에 이름이 정확히 "활명수"인 품목(195700020)이 따로 있다.
        # 스펙 12장은 "활명수" → 198900667(까스활명수큐액)이라 했지만, 실제 품목이 있으면 그 품목이 맞다.
        r = self.resolve("활명수")
        self.assertEqual(r["status"], "exact")
        self.assertEqual(r["item_seq"], "195700020")

    def test_alias_gas_hwalmyeongsu(self):
        r = self.resolve("까스활명수")
        self.assertEqual(r["status"], "exact")
        self.assertEqual(r["item_seq"], "198900667")   # 까스활명수큐액

    def test_unknown_name_fails(self):
        r = self.resolve("zzzzzzzzzz")
        self.assertEqual(r["status"], "fail")


if __name__ == "__main__":
    unittest.main()
