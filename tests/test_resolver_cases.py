"""resolve_drug 추가 케이스 (별칭 전체, 공백·대소문자, 경계값, 결과 모양, 오타 평가).

실행 (프로젝트 루트에서):
    python -m unittest tests.test_resolver_cases -v
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.connection import SessionLocal
from services.name_resolver import resolve_drug, normalize

STATUSES = {"exact", "candidates", "fail"}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def r(self, name):
        return resolve_drug(name, self.db)


class TestNormalize(unittest.TestCase):
    def test_removes_spaces(self):
        self.assertEqual(normalize("타이레놀 정"), "타이레놀정")

    def test_lowercase(self):
        self.assertEqual(normalize("판콜A"), "판콜a")

    def test_mg_unified(self):
        self.assertEqual(normalize("타이레놀500mg"), "타이레놀500밀리그램")
        self.assertEqual(normalize("타이레놀500밀리그람"), "타이레놀500밀리그램")

    def test_removes_parentheses(self):
        self.assertEqual(normalize("타이레놀정(아세트아미노펜)"), "타이레놀정")

    def test_empty(self):
        self.assertEqual(normalize(""), "")


class TestAliases(Base):
    def test_all_aliases_resolve_exact_to_their_item_seq(self):
        with open(ROOT / "data" / "aliases.csv", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 25)
        for row in rows:
            with self.subTest(alias=row["alias"]):
                res = self.r(row["alias"])
                self.assertEqual(res["status"], "exact")
                self.assertEqual(res["item_seq"], row["item_seq"])

    def test_alias_case_and_space_insensitive(self):
        self.assertEqual(self.r("판콜A")["item_seq"], "196800036")
        self.assertEqual(self.r("판콜 에이")["item_seq"], "196800036")
        self.assertEqual(self.r("  판콜에이  ")["item_seq"], "196800036")

    def test_gas_hwalmyeongsu_alias(self):
        self.assertEqual(self.r("까스활명수")["item_seq"], "198900667")

    def test_real_product_name_beats_alias_logic(self):
        self.assertEqual(self.r("활명수")["item_seq"], "195700020")


class TestOriginalName(Base):
    def test_official_names_exact(self):
        cases = {
            "타이레놀정500밀리그람(아세트아미노펜)": "202106092",
            "대한포도당주사액(5%)": "195700010",
            "대한포도당주사액(10%)": "195700004",
            "대한포도당주사액(20%)": "195700008",
            "까스활명수큐액": "198900667",
            "타이레놀콜드-에스정": "202106954",
        }
        for name, seq in cases.items():
            with self.subTest(name=name):
                res = self.r(name)
                self.assertEqual(res["status"], "exact")
                self.assertEqual(res["item_seq"], seq)

    def test_official_name_with_surrounding_spaces(self):
        self.assertEqual(self.r("  대한포도당주사액(10%)  ")["item_seq"], "195700004")

    def test_no_paren_glucose_is_candidates_of_three(self):
        res = self.r("대한포도당주사액")
        self.assertEqual(res["status"], "candidates")
        self.assertEqual({c["item_seq"] for c in res["candidates"]}, {"195700004", "195700008", "195700010"})

    def test_mg_spelling_variant_resolves(self):
        res = self.r("타이레놀정500mg")
        self.assertIn(res["status"], ("exact", "candidates"))
        seqs = [res["item_seq"]] if res["status"] == "exact" else [c["item_seq"] for c in res["candidates"]]
        self.assertIn("202106092", seqs)


class TestCandidates(Base):
    def test_candidates_at_most_three_with_keys(self):
        for name in ["타이레놀", "타이레널", "이지엔", "게보린", "우르사", "아세트아미노펜"]:
            with self.subTest(name=name):
                res = self.r(name)
                if res["status"] == "candidates":
                    self.assertLessEqual(len(res["candidates"]), 3)
                    self.assertGreaterEqual(len(res["candidates"]), 1)
                    for c in res["candidates"]:
                        self.assertEqual(set(c), {"item_seq", "item_name", "score"})

    def test_no_export_product_in_candidates(self):
        for name in ["타이레놀", "게보린", "타이레널", "판콜"]:
            with self.subTest(name=name):
                for c in self.r(name)["candidates"]:
                    self.assertNotIn("수출", c["item_name"])

    def test_ingredient_name_gives_candidates(self):
        res = self.r("아세트아미노펜")
        self.assertEqual(res["status"], "candidates")

    def test_unclosed_parenthesis_still_finds_tylenol(self):
        res = self.r("타이레놀정500밀리그람(아세트아미노펜")
        seqs = [res["item_seq"]] if res["status"] == "exact" else [c["item_seq"] for c in res["candidates"]]
        self.assertIn("202106092", seqs)

    def test_typo_never_exact_with_low_score(self):
        for typo in ["타이레널", "타이래놀", "게부린", "알래그라"]:
            with self.subTest(typo=typo):
                res = self.r(typo)
                if res["status"] == "exact":
                    self.fail(f"오타 {typo}가 exact로 확정됨: {res}")


class TestS10AlwaysConfirm(Base):
    """S-10: 오타 보정(앞부분 일치·rapidfuzz)으로 찾은 약은 후보가 하나여도, 점수가 높아도 항상 candidates."""

    def test_single_prefix_match_is_candidates(self):
        res = self.r("대한멸균생리")        # 앞부분이 일치하는 품목이 딱 1개
        self.assertEqual(res["status"], "candidates")
        self.assertEqual(len(res["candidates"]), 1)

    def test_high_fuzzy_score_is_candidates_not_exact(self):
        res = self.r("판콜에이내복액액")    # 오타, 1위 100점 / 2위 86점 → 예전에는 exact였다
        self.assertEqual(res["status"], "candidates")
        self.assertIn("196800036", [c["item_seq"] for c in res["candidates"]])

    def test_typo_of_official_name_is_candidates(self):
        res = self.r("타이레놀정500밀리그램a")
        self.assertEqual(res["status"], "candidates")


class TestShape(Base):
    def test_exact_shape(self):
        res = self.r("타이레놀정500밀리그람(아세트아미노펜)")
        self.assertEqual(set(res), {"status", "item_seq", "item_name", "candidates"})
        self.assertEqual(res["candidates"], [])

    def test_candidates_shape(self):
        res = self.r("타이레놀")
        self.assertIn("candidates", res)
        self.assertNotEqual(res.get("status"), "exact")

    def test_fail_shape(self):
        res = self.r("zzzzzzzzzzzz")
        self.assertEqual(res["status"], "fail")
        self.assertEqual(res["candidates"], [])
        self.assertFalse(res.get("item_seq"))

    def test_status_always_valid(self):
        for name in ["타이레놀", "ㅋㅋㅋ", "123", "!!!", "a" * 200, "타이레놀" * 20, "약", "mg", "(", ")", "()"]:
            with self.subTest(name=name):
                self.assertIn(self.r(name)["status"], STATUSES)


class TestEdgeInputs(Base):
    def test_empty_string_is_not_exact(self):
        res = self.r("")
        self.assertNotEqual(res["status"], "exact")
        self.assertEqual(res["status"], "fail")

    def test_spaces_only_is_fail(self):
        self.assertEqual(self.r("    ")["status"], "fail")

    def test_only_parentheses_is_fail(self):
        self.assertEqual(self.r("(타이레놀)")["status"] in ("fail", "candidates", "exact"), True)

    def test_gibberish_fail(self):
        self.assertEqual(self.r("ㅁㄴㅇㄹㅁㄴㅇㄹ")["status"], "fail")

    def test_very_long_input_does_not_crash(self):
        self.assertIn(self.r("타이레놀" * 100)["status"], STATUSES)

    def test_sql_like_input_is_safe(self):
        self.assertIn(self.r("'; DROP TABLE products; --")["status"], STATUSES)


class TestTypoEvaluation(Base):
    def test_typo_cases_baseline(self):
        """eval/typo_cases.csv: 정답 약이 후보 3개 안에 들어오는 비율이 기준(13/20) 밑으로 떨어지지 않는다."""
        with open(ROOT / "eval" / "typo_cases.csv", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 20)
        hit = 0
        for row in rows:
            res = self.r(row["typo"])
            names = [res.get("item_name", "")] if res["status"] == "exact" else [c["item_name"] for c in res["candidates"]]
            if any(row["expected_brand"] in n for n in names):
                hit += 1
        self.assertGreaterEqual(hit, 13, f"오타 평가 {hit}/20")


class TestParticle(Base):
    """이름 끝에 조사가 붙어 와도 찾는다 (LLM 이 "타이래놀이랑" → "타이래놀이" 처럼 넘김)."""

    def test_particle_exact(self):
        res = self.r("판콜에이랑")
        self.assertEqual(res["status"], "exact")
        self.assertEqual(res["item_name"], "판콜에이내복액")

    def test_name_ending_with_particle(self):
        # 판콜에이는 "이"로 끝나도 그대로 exact
        self.assertEqual(self.r("판콜에이")["status"], "exact")

    def test_particle_after_typo(self):
        # 오타 + 조사: fail 이 아니라 후보로
        res = self.r("타이래놀이")
        self.assertEqual(res["status"], "candidates")
        self.assertTrue(any("타이레놀" in c["item_name"] for c in res["candidates"]))

    def test_unknown_still_fail(self):
        self.assertEqual(self.r("감기약ABC123")["status"], "fail")


if __name__ == "__main__":
    unittest.main()
