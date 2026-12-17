"""check_dur / check_daily_dose 추가 케이스 (연령·노인·투여기간·경계값·중복·빈 입력 등).

실행 (프로젝트 루트에서):
    python -m unittest tests.test_judge_cases -v
"""
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database.connection import SessionLocal
from services.judge_service import check_dur, check_daily_dose

YEAR = date.today().year

PANCOL = "196800036"      # 판콜에이내복액 (일반)
TYLENOL = "202106092"     # 타이레놀정500 (일반, 아세트아미노펜)
SPORANOX = "202105228"    # 스포라녹스캡슐
JOCO = "200807527"        # 조코정20mg (전문)
KONOPEN = "199907257"     # 코노펜 (전문)
SETOPEN = "200200662"     # 세토펜8시간이알서방정 (아세트아미노펜, 12세 미만 금기)
IJEONG = "200003011"      # 이지정 (디시클로민, 6개월 이하 금기)
SYCLPEN = "199502223"     # 시클펜정 (65세 이상 금기)
DAXPEN = "200000930"      # 닥스펜정 (덱시부프로펜, 노인주의)
OTRIVIN = "199806459"     # 오트리빈멘톨0.1%분무제 (투여기간 7일)
POMEREL = "202201869"     # 포머렐정 (임부금기 1등급, 일반)
NAXEN = "197500016"       # 낙센 (나프록센)
TAXEN = "200710782"       # 탁센연질캡슐 (나프록센)
BRUFEN = "197700120"      # 부루펜 (이부프로펜)
ADVIL = "200109769"       # 애드빌 (이부프로펜)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def dur(self, seqs, pregnant=False, birth_year=None, conditions=None):
        return check_dur(seqs, pregnant, birth_year, conditions or [], self.db)

    @staticmethod
    def of(result, type_, seq=None):
        found = [f for f in result["findings"] if f["type"] == type_]
        if seq is not None:
            found = [f for f in found if seq in f["item_seqs"]]
        return found


class TestAge(Base):
    def test_age_under12_child_matches(self):
        r = self.dur([SETOPEN], birth_year=YEAR - 5)
        self.assertTrue(self.of(r, "age", SETOPEN))

    def test_age_under12_adult_no_match(self):
        r = self.dur([SETOPEN], birth_year=YEAR - 30)
        self.assertEqual(self.of(r, "age", SETOPEN), [])

    def test_age_boundary_12_is_included_by_birthday_uncertainty(self):
        # 올해-출생연도 = 12 → 만 나이 12 또는 11. 11은 "12세 미만"이라 걸린다
        r = self.dur([SETOPEN], birth_year=YEAR - 12)
        self.assertTrue(self.of(r, "age", SETOPEN))

    def test_age_boundary_13_no_match(self):
        r = self.dur([SETOPEN], birth_year=YEAR - 13)
        self.assertEqual(self.of(r, "age", SETOPEN), [])

    def test_age_finding_is_confirmed_and_title(self):
        r = self.dur([SETOPEN], birth_year=YEAR - 5)
        f = self.of(r, "age", SETOPEN)[0]
        self.assertEqual(f["level"], "confirmed")
        self.assertEqual(r["level"], "confirmed")
        self.assertEqual(r["title"], "복용하지 마세요")

    def test_age_detail_phrase(self):
        r = self.dur([SETOPEN], birth_year=YEAR - 5)
        f = self.of(r, "age", SETOPEN)[0]
        self.assertTrue(f["detail"].startswith("12세 미만는 복용하지 마세요 (DUR 특정연령대금기)."))
        self.assertEqual(f["source"], "DUR 특정연령대금기")

    def test_age_months_rule_infant_matches(self):
        r = self.dur([IJEONG], birth_year=YEAR)
        self.assertTrue(self.of(r, "age", IJEONG))

    def test_age_months_rule_child_no_match(self):
        r = self.dur([IJEONG], birth_year=YEAR - 5)
        self.assertEqual(self.of(r, "age", IJEONG), [])

    def test_age_over_rule_senior_matches(self):
        r = self.dur([SYCLPEN], birth_year=YEAR - 70)
        self.assertTrue(self.of(r, "age", SYCLPEN))

    def test_age_over_rule_adult_no_match(self):
        r = self.dur([SYCLPEN], birth_year=YEAR - 30)
        self.assertEqual(self.of(r, "age", SYCLPEN), [])

    def test_age_finding_deduplicated(self):
        r = self.dur([SETOPEN], birth_year=YEAR - 5)
        keys = [(f["item_seqs"][0], f["ingredient"], f["detail"]) for f in self.of(r, "age")]
        self.assertEqual(len(keys), len(set(keys)))

    def test_age_skipped_without_birth_year_has_notice_once(self):
        r = self.dur([SETOPEN, IJEONG])
        self.assertEqual(self.of(r, "age"), [])
        self.assertEqual(r["notices"].count("나이 정보가 없어 연령 금기는 확인하지 않았어요."), 1)

    def test_birth_year_given_has_no_age_notice(self):
        r = self.dur([TYLENOL], birth_year=YEAR - 30)
        self.assertNotIn("나이 정보가 없어 연령 금기는 확인하지 않았어요.", r["notices"])


class TestElderly(Base):
    def test_elderly_70_matches_caution(self):
        r = self.dur([DAXPEN], birth_year=YEAR - 70)
        f = self.of(r, "elderly", DAXPEN)
        self.assertTrue(f)
        self.assertEqual(f[0]["level"], "caution")
        self.assertEqual(f[0]["detail"], "65세 이상은 주의가 필요한 성분이에요 (DUR 노인주의).")

    def test_elderly_30_no_match(self):
        r = self.dur([DAXPEN], birth_year=YEAR - 30)
        self.assertEqual(self.of(r, "elderly"), [])

    def test_elderly_boundary_65_included(self):
        # 올해-출생연도 = 65 → 만 65 또는 64. 65가 있어서 걸린다
        r = self.dur([DAXPEN], birth_year=YEAR - 65)
        self.assertTrue(self.of(r, "elderly", DAXPEN))

    def test_elderly_boundary_64_excluded(self):
        r = self.dur([DAXPEN], birth_year=YEAR - 64)
        self.assertEqual(self.of(r, "elderly"), [])

    def test_elderly_only_title_is_consult(self):
        r = self.dur([DAXPEN], birth_year=YEAR - 70)
        if all(f["type"] == "elderly" for f in r["findings"]):
            self.assertEqual(r["level"], "caution")
            self.assertEqual(r["title"], "복용 전 약사와 상담하세요")

    def test_elderly_once_per_ingredient(self):
        r = self.dur([DAXPEN], birth_year=YEAR - 70)
        keys = [(f["item_seqs"][0], f["ingredient"]) for f in self.of(r, "elderly")]
        self.assertEqual(len(keys), len(set(keys)))


class TestDuration(Base):
    def test_duration_found(self):
        r = self.dur([OTRIVIN])
        f = self.of(r, "duration", OTRIVIN)
        self.assertTrue(f)
        self.assertEqual(f[0]["level"], "caution")
        self.assertIn("7일을 넘겨 복용하지 마세요", f[0]["detail"])

    def test_duration_does_not_need_birth_year(self):
        r = self.dur([OTRIVIN], birth_year=None)
        self.assertTrue(self.of(r, "duration", OTRIVIN))

    def test_duration_title_and_level(self):
        r = self.dur([OTRIVIN], birth_year=YEAR - 30)
        self.assertEqual(r["level"], "caution")
        self.assertEqual(r["title"], "복용 전 약사와 상담하세요")


class TestPregnancy(Base):
    def test_pregnancy_grade1_detail(self):
        r = self.dur([POMEREL], pregnant=True)
        f = self.of(r, "pregnancy", POMEREL)
        self.assertTrue(f)
        self.assertTrue(f[0]["detail"].startswith("임신 중 복용하지 마세요 (임부금기 1등급)."))

    def test_pregnancy_false_no_finding(self):
        r = self.dur([POMEREL], pregnant=False)
        self.assertEqual(self.of(r, "pregnancy"), [])

    def test_pregnancy_grade2_exact_phrase(self):
        r = self.dur([PANCOL], pregnant=True)
        details = {f["detail"] for f in self.of(r, "pregnancy")}
        self.assertEqual(details, {"임신 중에는 의사가 필요하다고 판단할 때만 복용해요. 의사·약사와 상담하세요 (임부금기 2등급)."})

    def test_pregnancy_dedup(self):
        r = self.dur([PANCOL], pregnant=True)
        keys = [(f["item_seqs"][0], f["ingredient"], f["grade"]) for f in self.of(r, "pregnancy")]
        self.assertEqual(len(keys), len(set(keys)))

    def test_pregnancy_1st_grade_title_wins_over_2nd(self):
        r = self.dur([POMEREL, PANCOL], pregnant=True)
        self.assertEqual(r["title"], "복용하지 마세요")


class TestDuplicates(Base):
    def test_same_ingredient_ibuprofen(self):
        r = self.dur([BRUFEN, ADVIL])
        f = self.of(r, "duplicate_ingredient")
        self.assertTrue(f)
        self.assertTrue(any(set(x["item_seqs"]) == {BRUFEN, ADVIL} for x in f))

    def test_same_ingredient_naproxen(self):
        r = self.dur([NAXEN, TAXEN])
        f = self.of(r, "duplicate_ingredient")
        self.assertTrue(any(set(x["item_seqs"]) == {NAXEN, TAXEN} for x in f))

    def test_duplicate_detail_phrase(self):
        r = self.dur([PANCOL, TYLENOL])
        f = self.of(r, "duplicate_ingredient")[0]
        self.assertEqual(f["detail"], "두 약 모두 아세트아미노펜이 들어 있어요. 같은 성분을 겹쳐 먹게 돼요.")
        self.assertEqual(f["source"], "허가정보 성분")

    def test_different_ingredients_no_duplicate(self):
        r = self.dur([TYLENOL, BRUFEN])
        self.assertEqual(self.of(r, "duplicate_ingredient"), [])

    def test_single_drug_no_pair_findings(self):
        r = self.dur([TYLENOL])
        for t in ("duplicate_ingredient", "combination", "efficacy_duplicate"):
            self.assertEqual(self.of(r, t), [])

    def test_three_drugs_one_shared_ingredient_single_finding(self):
        # 타이레놀·판콜에이·세토펜 모두 아세트아미노펜 → finding 1개, 약 3개
        r = self.dur([TYLENOL, PANCOL, SETOPEN])
        f = [x for x in self.of(r, "duplicate_ingredient") if x["ingredient"] == "아세트아미노펜"]
        self.assertEqual(len(f), 1)
        self.assertEqual(set(f[0]["item_seqs"]), {TYLENOL, PANCOL, SETOPEN})

    def test_efficacy_duplicate_detail_phrase(self):
        r = self.dur([NAXEN, TAXEN, BRUFEN, ADVIL, TYLENOL])
        for f in self.of(r, "efficacy_duplicate"):
            self.assertEqual(f["level"], "confirmed")
            self.assertTrue(f["detail"].startswith("두 약 모두 "))
            self.assertTrue(f["detail"].endswith("계열이에요 (DUR 효능군중복)."))
            self.assertGreaterEqual(len(f["item_seqs"]), 2)


class TestCombination(Base):
    def test_combination_reverse_order_same(self):
        a = self.of(self.dur([SPORANOX, JOCO]), "combination")
        b = self.of(self.dur([JOCO, SPORANOX]), "combination")
        self.assertEqual(len(a), len(b))
        self.assertEqual(len(b), 1)

    def test_combination_detail_phrase(self):
        f = self.of(self.dur([SPORANOX, JOCO]), "combination")[0]
        self.assertIn("는 함께 복용하면 안 돼요 (DUR 병용금기).", f["detail"])
        self.assertEqual(f["source"], "DUR 병용금기")

    def test_combination_single_drug_none(self):
        self.assertEqual(self.of(self.dur([SPORANOX]), "combination"), [])
        self.assertEqual(self.of(self.dur([JOCO]), "combination"), [])

    def test_combination_with_unrelated_third_drug_still_one(self):
        r = self.dur([SPORANOX, JOCO, TYLENOL])
        self.assertEqual(len(self.of(r, "combination")), 1)

    def test_combination_title(self):
        self.assertEqual(self.dur([SPORANOX, JOCO])["title"], "함께 복용하지 마세요")


class TestConditions(Base):
    def test_asthma(self):
        r = self.dur([PANCOL], conditions=["천식"])
        f = self.of(r, "condition_text", PANCOL)
        self.assertTrue(f)
        self.assertTrue(f[0]["chunk_id"].startswith(PANCOL + ":"))
        self.assertIn("천식", f[0]["quote"])
        self.assertEqual(f[0]["detail"], "판콜에이내복액 주의사항에 '천식'가 나와요.")

    def test_no_conditions_no_condition_text(self):
        self.assertEqual(self.of(self.dur([PANCOL]), "condition_text"), [])

    def test_unknown_condition_ignored(self):
        r = self.dur([PANCOL], conditions=["감기"])
        self.assertEqual(self.of(r, "condition_text"), [])

    def test_one_quote_per_drug_and_word(self):
        r = self.dur([PANCOL], conditions=["고혈압", "천식", "당뇨"])
        keys = [(f["item_seqs"][0], f["detail"]) for f in self.of(r, "condition_text")]
        self.assertEqual(len(keys), len(set(keys)))

    def test_quote_contains_word_from_detail(self):
        r = self.dur([PANCOL], conditions=["고혈압", "천식", "당뇨"])
        for f in self.of(r, "condition_text"):
            word = f["detail"].split("'")[1]
            self.assertIn(word, f["quote"])

    def test_prescription_drug_never_has_condition_text(self):
        r = self.dur([KONOPEN, JOCO], conditions=["고혈압", "당뇨", "천식"])
        self.assertEqual(self.of(r, "condition_text"), [])

    def test_prescription_notice_per_prescription_drug(self):
        r = self.dur([KONOPEN, JOCO])
        notice = "처방의약품은 쉬운 설명과 지병 관련 주의 정보가 없어요. 복용 전에 의사·약사와 상담하세요."
        self.assertGreaterEqual(r["notices"].count(notice), 1)

    def test_condition_only_is_caution(self):
        r = self.dur([PANCOL], conditions=["천식"])
        if all(f["type"] == "condition_text" for f in r["findings"]):
            self.assertEqual(r["level"], "caution")


class TestShapeAndEdge(Base):
    def test_empty_item_seqs(self):
        r = self.dur([])
        self.assertEqual(r["level"], "unknown")
        self.assertEqual(r["drugs"], [])
        self.assertEqual(r["findings"], [])

    def test_drugs_keep_input_order_and_flags(self):
        r = self.dur([TYLENOL, PANCOL])
        self.assertEqual([d["item_seq"] for d in r["drugs"]], [TYLENOL, PANCOL])
        self.assertTrue(all(isinstance(d["has_easy"], bool) for d in r["drugs"]))

    def test_otc_type_values(self):
        r = self.dur([PANCOL, JOCO])
        self.assertEqual({d["item_seq"]: d["otc_type"] for d in r["drugs"]},
                         {PANCOL: "일반의약품", JOCO: "전문의약품"})

    def test_data_as_of_is_set(self):
        self.assertTrue(self.dur([TYLENOL])["data_as_of"])

    def test_confirmed_beats_caution(self):
        r = self.dur([SPORANOX, JOCO, OTRIVIN])
        self.assertEqual(r["level"], "confirmed")

    def test_combination_title_beats_pregnancy(self):
        r = self.dur([SPORANOX, JOCO], pregnant=True)
        self.assertEqual(r["title"], "함께 복용하지 마세요")

    def test_every_finding_has_required_keys(self):
        r = self.dur([PANCOL, TYLENOL, SPORANOX, JOCO, OTRIVIN], pregnant=True,
                     birth_year=YEAR - 70, conditions=["고혈압"])
        for f in r["findings"]:
            for k in ("type", "level", "item_seqs", "source", "detail"):
                self.assertIn(k, f)
            self.assertIn(f["level"], ("confirmed", "caution"))
            self.assertIsInstance(f["detail"], str)

    def test_missing_drug_mixed_with_real_one(self):
        r = self.dur([TYLENOL, "000000000"])
        self.assertEqual([d["item_seq"] for d in r["drugs"]], [TYLENOL])
        self.assertTrue(any("000000000" in n for n in r["notices"]))

    def test_does_not_mutate_input_list(self):
        seqs = [PANCOL, TYLENOL]
        self.dur(seqs, conditions=["고혈압"])
        self.assertEqual(seqs, [PANCOL, TYLENOL])


class TestDailyDose(Base):
    @staticmethod
    def one(seq, per, times):
        return {"item_seq": seq, "per_dose": per, "times_per_day": times}

    def acet(self, r):
        return [x for x in r["results"] if x["ingredient"] == "아세트아미노펜"]

    def test_single_drug_under_max(self):
        r = check_daily_dose([self.one(TYLENOL, 2, 2)], self.db)
        self.assertEqual(self.acet(r)[0]["total_mg"], 2000)
        self.assertFalse(self.acet(r)[0]["exceeded"])
        self.assertEqual(r["findings"], [])

    def test_single_drug_over_max(self):
        r = check_daily_dose([self.one(TYLENOL, 2, 5)], self.db)
        self.assertEqual(self.acet(r)[0]["total_mg"], 5000)
        self.assertTrue(self.acet(r)[0]["exceeded"])
        self.assertEqual(r["findings"][0]["item_seqs"], [TYLENOL])

    def test_exactly_max_is_not_exceeded(self):
        r = check_daily_dose([self.one(TYLENOL, 2, 4)], self.db)   # 4,000mg
        self.assertEqual(self.acet(r)[0]["total_mg"], 4000)
        self.assertFalse(self.acet(r)[0]["exceeded"])

    def test_detail_phrase(self):
        r = check_daily_dose([self.one(TYLENOL, 2, 5)], self.db)
        self.assertEqual(r["findings"][0]["detail"], "아세트아미노펜 하루 합계 5000mg으로 최대 4000mg을 넘어요.")
        self.assertEqual(r["findings"][0]["source"], "DUR 용량주의")

    def test_empty_doses(self):
        r = check_daily_dose([], self.db)
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["results"], [])

    def test_object_style_doses_same_as_dict(self):
        d = check_daily_dose([self.one(TYLENOL, 2, 5)], self.db)
        o = check_daily_dose([SimpleNamespace(item_seq=TYLENOL, per_dose=2, times_per_day=5)], self.db)
        self.assertEqual(d, o)

    def test_three_acetaminophen_drugs_sum(self):
        r = check_daily_dose([self.one(TYLENOL, 1, 3), self.one(PANCOL, 1, 3), self.one(SETOPEN, 1, 1)], self.db)
        self.assertEqual(len(self.acet(r)), 1)
        self.assertGreater(self.acet(r)[0]["total_mg"], 3000)

    def test_unrelated_drugs_dont_mix(self):
        r = check_daily_dose([self.one(TYLENOL, 1, 1), self.one(BRUFEN, 1, 1)], self.db)
        self.assertFalse(any(f["ingredient"] == "아세트아미노펜" for f in r["findings"]))

    def test_result_keys(self):
        r = check_daily_dose([self.one(TYLENOL, 1, 1)], self.db)
        self.assertEqual(set(r), {"findings", "results", "notices"})


class InteractionTextTest(unittest.TestCase):
    CAROL = "200703429"     # 캐롤에프정 (이부프로펜아르기닌)
    ASPIRIN = "200108429"   # 아스피린프로텍트정100밀리그람

    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def inter(self, r):
        return [f for f in r["findings"] if f["type"] == "interaction_text"]

    def test_both_sides_found(self):
        r = check_dur([self.CAROL, self.ASPIRIN], False, None, [], self.db)
        self.assertEqual(r["level"], "caution")
        found = self.inter(r)
        self.assertEqual(len(found), 2)
        quotes = {f["item_seqs"][0]: f["quote"] for f in found}
        self.assertIn("아스피린", quotes[self.CAROL])
        self.assertIn("이부프로펜", quotes[self.ASPIRIN])
        for f in found:
            self.assertEqual(f["level"], "caution")
            self.assertTrue(f["chunk_id"].startswith(f["item_seqs"][0] + ":"))

    def test_single_drug_has_none(self):
        r = check_dur([self.CAROL], False, None, [], self.db)
        self.assertEqual(self.inter(r), [])

    def test_confirmed_stays_confirmed(self):
        r = check_dur([PANCOL, TYLENOL], False, None, [], self.db)
        self.assertEqual(r["level"], "confirmed")


if __name__ == "__main__":
    unittest.main()
