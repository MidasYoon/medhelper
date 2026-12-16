"""check_dur / check_daily_dose 테스트 (03_spec.md 12장). DB(MySQL medhelper)에 접속해서 확인한다. LLM은 쓰지 않는다.

실행 (프로젝트 루트에서):
    python -m unittest tests.test_judge -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.connection import SessionLocal
from services.judge_service import check_dur, check_daily_dose

PANCOL = "196800036"     # 판콜에이내복액
TYLENOL = "202106092"    # 타이레놀정500밀리그람(아세트아미노펜)
SPORANOX = "202105228"   # 스포라녹스캡슐
JOCO = "200807527"       # 조코정20mg (전문의약품)


class JudgeTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def dur(self, item_seqs, pregnant=False, birth_year=None, conditions=None):
        return check_dur(item_seqs, pregnant, birth_year, conditions or [], self.db)

    @staticmethod
    def of_type(result, type_):
        return [f for f in result["findings"] if f["type"] == type_]


class TestCheckDur(JudgeTestBase):
    def test_duplicate_ingredient(self):
        r = self.dur([PANCOL, TYLENOL])
        found = self.of_type(r, "duplicate_ingredient")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["ingredient"], "아세트아미노펜")
        self.assertEqual(found[0]["level"], "confirmed")
        self.assertEqual(r["level"], "confirmed")
        self.assertEqual(r["title"], "함께 복용하지 마세요")

    def test_combination_same_pair_once(self):
        r = self.dur([SPORANOX, JOCO])
        found = self.of_type(r, "combination")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["level"], "confirmed")
        self.assertEqual(set(found[0]["item_seqs"]), {SPORANOX, JOCO})

    def test_pregnancy_grade1(self):
        r = self.dur([JOCO], pregnant=True)
        found = self.of_type(r, "pregnancy")
        self.assertTrue(found)
        self.assertTrue(all(f["level"] == "confirmed" for f in found))
        self.assertIn("1등급", {f["grade"] for f in found})
        self.assertEqual(r["title"], "복용하지 마세요")

    def test_pregnancy_grade2_title(self):
        r = self.dur([PANCOL], pregnant=True)
        found = self.of_type(r, "pregnancy")
        self.assertTrue(found)
        self.assertEqual({f["grade"] for f in found}, {"2등급"})
        self.assertTrue(all(f["level"] == "confirmed" for f in found))
        self.assertEqual(r["title"], "의사 판단 없이 복용하지 마세요")

    def test_not_pregnant_has_no_pregnancy_finding(self):
        r = self.dur([PANCOL, JOCO], pregnant=False)
        self.assertEqual(self.of_type(r, "pregnancy"), [])

    def test_condition_text_with_quote(self):
        r = self.dur([PANCOL], conditions=["고혈압"])
        found = self.of_type(r, "condition_text")
        self.assertTrue(found)
        self.assertEqual(found[0]["level"], "caution")
        self.assertTrue(found[0]["quote"])
        self.assertIn("고혈압", found[0]["quote"])

    def test_prescription_notice(self):
        r = self.dur([JOCO], conditions=["고혈압"])
        self.assertTrue(any("처방의약품" in n for n in r["notices"]))
        self.assertEqual(self.of_type(r, "condition_text"), [])

    def test_no_birth_year_notice(self):
        r = self.dur([PANCOL])
        self.assertIn("나이 정보가 없어 연령 금기는 확인하지 않았어요.", r["notices"])

    def test_unknown_when_no_findings(self):
        r = self.dur([TYLENOL])
        self.assertEqual(r["level"], "unknown")
        self.assertTrue(r["title"].startswith("공식 데이터에서 확인되지 않았어요"))

    def test_unknown_drug_goes_to_notices(self):
        r = self.dur(["000000000"])
        self.assertTrue(any("000000000" in n for n in r["notices"]))
        self.assertEqual(r["drugs"], [])

    def test_detail_has_no_empty_reason(self):
        r = self.dur([PANCOL, TYLENOL, SPORANOX, JOCO], pregnant=True)
        for f in r["findings"]:
            self.assertIsInstance(f["detail"], str)
            self.assertNotIn("사유: None", f["detail"])
            self.assertNotIn("사유: -", f["detail"])

    def test_result_shape(self):
        r = self.dur([PANCOL, TYLENOL], pregnant=True, birth_year=1950, conditions=["고혈압"])
        for key in ("level", "title", "drugs", "findings", "profile_applied",
                    "notices", "supplement_warnings", "data_as_of"):
            self.assertIn(key, r)
        self.assertIn(r["level"], ("confirmed", "caution", "unknown"))
        self.assertEqual(r["profile_applied"],
                         {"pregnant": True, "conditions": ["고혈압"], "birth_year": 1950})


class TestCheckDailyDose(JudgeTestBase):
    @staticmethod
    def doses(tylenol_times):
        return [
            {"item_seq": PANCOL, "per_dose": 1, "times_per_day": 3},
            {"item_seq": TYLENOL, "per_dose": 2, "times_per_day": tylenol_times},
        ]

    def test_not_exceeded(self):
        r = check_daily_dose(self.doses(3), self.db)
        acet = [x for x in r["results"] if x["ingredient"] == "아세트아미노펜"][0]
        self.assertEqual(acet["total_mg"], 3900)
        self.assertEqual(acet["max_mg"], 4000)
        self.assertFalse(acet["exceeded"])
        self.assertEqual(r["findings"], [])

    def test_exceeded(self):
        r = check_daily_dose(self.doses(4), self.db)
        acet = [x for x in r["results"] if x["ingredient"] == "아세트아미노펜"][0]
        self.assertEqual(acet["total_mg"], 4900)
        self.assertTrue(acet["exceeded"])
        self.assertEqual(len(r["findings"]), 1)
        self.assertEqual(r["findings"][0]["type"], "daily_max")
        self.assertEqual(r["findings"][0]["level"], "confirmed")


if __name__ == "__main__":
    unittest.main()
