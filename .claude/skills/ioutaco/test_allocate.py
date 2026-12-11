import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from allocate import TZ, plan

ME = "UME"
A = "UAAA"
B = "UBBB"


def ts(y, m, d, h=12):
    return "%d.000100" % datetime(y, m, d, h, tzinfo=TZ).timestamp()


THU_5PM = datetime(2026, 12, 10, 17, tzinfo=TZ).timestamp()
FRI_5PM = datetime(2026, 12, 11, 17, tzinfo=TZ).timestamp()


def iou(text, at, replies=(), thread_ts=None):
    return {"channel": "C1", "ts": at, "thread_ts": thread_ts, "text": text, "thread_replies": list(replies)}


def run(ious, now=THU_5PM, today=()):
    return plan({"me": ME, "now": now, "ious": ious, "today_messages": list(today)})


class PlanTest(unittest.TestCase):
    def test_pays_leftover_today(self):
        p = run([iou("<@%s> :iou-taco: :iou-taco:" % A, ts(2026, 12, 10))], today=["<@%s> :taco:" % B])
        self.assertEqual(p["used_today"], 1)
        self.assertEqual([(x["user"], x["tacos"]) for x in p["payments"]], [(A, 2)])
        self.assertEqual(p["payments"][0]["thread_ts"], ts(2026, 12, 10))

    def test_multi_recipient_costs_each(self):
        p = run([], today=["<@%s> <@%s|Bee> :taco::taco:" % (A, B)])
        self.assertEqual(p["used_today"], 4)

    def test_manager_allowance_of_ten(self):
        p = plan({"me": ME, "now": FRI_5PM, "allowance": 10, "today_messages": ["<@UX> :taco::taco:"],
                  "ious": [iou("<@%s> %s" % (A, ":iou-taco:" * 12), ts(2026, 12, 10))]})
        self.assertEqual(p["left_today"], 8)
        got = [(x["tacos"], x["post_at_local"][:3]) for x in p["payments"]]
        self.assertEqual(got, [(10, "Sat"), (2, "Sun")])  # blocks of 10; 10 doesn't fit in today's 8

    def test_no_allowance_means_five(self):
        self.assertEqual(run([])["left_today"], 5)

    def test_reactions_cost_one_each(self):
        p = plan({"me": ME, "now": THU_5PM, "ious": [], "today_messages": [], "today_reactions": [A, B, ME]})
        self.assertEqual(p["used_today"], 2)

    def test_full_blocks_only_smaller_debt_jumps_queue(self):
        ious = [
            iou("<@%s> :iou-taco::iou-taco::iou-taco:" % A, ts(2026, 12, 9)),
            iou("<@%s> :iou-taco:" % B, ts(2026, 12, 10)),
        ]
        p = run(ious, today=["<@UX> :taco::taco::taco:"])  # 2 left
        self.assertEqual([(x["user"], x["tacos"]) for x in p["payments"]], [(B, 1)])
        self.assertEqual(p["unpaid_after_plan"][0]["owed"], 3)

    def test_already_paid_in_thread(self):
        at = ts(2026, 12, 9)
        paid = {"user": ME, "ts": ts(2026, 12, 9, 15), "text": "<@%s> :taco::taco:" % A}
        other = {"user": "UOTHER", "ts": ts(2026, 12, 9, 16), "text": "<@%s> :taco:" % A}
        p = run([iou("<@%s> :iou-taco::iou-taco:" % A, at, [paid, other])])
        self.assertEqual(p["payments"], [])
        self.assertEqual(p["unpaid_after_plan"], [])

    def test_partly_paid(self):
        at = ts(2026, 12, 9)
        paid = {"user": ME, "ts": ts(2026, 12, 9, 15), "text": "<@%s> :taco:" % A}
        p = run([iou("<@%s> :iou-taco::iou-taco::iou-taco:" % A, at, [paid])])
        self.assertEqual(p["payments"][0]["tacos"], 2)

    def test_lookback_two_weeks(self):
        p = run([iou("<@%s> :iou-taco:" % A, ts(2026, 11, 25)), iou("<@%s> :iou-taco:" % B, ts(2026, 11, 26))])
        self.assertEqual([x["user"] for x in p["payments"]], [B])

    def test_over_five_split_into_blocks_across_weekend(self):
        p = run([iou("<@%s> %s" % (A, ":iou-taco:" * 7), ts(2026, 12, 10))], now=FRI_5PM,
                today=["<@UX> :taco:"])  # 4 left today: 5-block doesn't fit
        got = [(x["tacos"], x["post_at_local"]) for x in p["payments"]]
        self.assertEqual(got, [(5, "Sat 12 Dec 10:00"), (2, "Sun 13 Dec 10:00")])

    def test_no_weekend_on_thursday(self):
        p = run([iou("<@%s> %s" % (A, ":iou-taco:" * 5), ts(2026, 12, 10))], today=["<@UX> :taco:"])
        self.assertEqual(p["payments"], [])

    def test_self_mention_and_other_taco_emoji_ignored(self):
        p = run([iou("<@%s> <@%s> :iou-taco:" % (ME, A), ts(2026, 12, 10))],
                today=["<@%s> :taco-wave: :christmas_taco:" % B])
        self.assertEqual(p["used_today"], 0)
        self.assertEqual([x["user"] for x in p["payments"]], [A])

    def test_iou_inside_thread_replies_to_parent(self):
        p = run([iou("<@%s> :iou-taco:" % A, ts(2026, 12, 10, 13), thread_ts=ts(2026, 12, 10))])
        self.assertEqual(p["payments"][0]["thread_ts"], ts(2026, 12, 10))


class PrinterTest(unittest.TestCase):
    def printer(self, now, today=(), ious=(), users=(A, B, "UCCC")):
        return plan({"me": ME, "now": now, "ious": list(ious), "today_messages": list(today),
                     "printer": list(users), "printer_channel": "CCEL"})

    def test_spends_leftover_after_ious(self):
        p = self.printer(THU_5PM, today=["<@UX> :taco:"], ious=[iou("<@%s> :iou-taco:" % A, ts(2026, 12, 10))])
        self.assertEqual(sum(x["tacos"] for x in p["payments"]), 4)
        self.assertEqual(p["payments"][0]["message"], "<@%s> :taco: paying off my IOU" % A)
        printed = p["payments"][1:]
        self.assertEqual(sum(x["tacos"] for x in printed), 3)
        self.assertTrue(all(x["thread_ts"] is None and x["channel"] == "CCEL" for x in printed))
        self.assertEqual(len(printed), 3)  # 3 tacos over 3 people: one each

    def test_nothing_left_nothing_printed(self):
        p = self.printer(THU_5PM, today=["<@UX> :taco::taco::taco::taco::taco:"])
        self.assertEqual(p["payments"], [])

    def test_rotation_moves_daily(self):
        thu = self.printer(THU_5PM, today=["<@UX> :taco::taco::taco::taco:"])  # 1 left
        fri = self.printer(FRI_5PM,today=["<@UX> :taco::taco::taco::taco:"])
        self.assertNotEqual(thu["payments"][0]["user"], fri["payments"][0]["user"])

    def test_least_recent_first(self):
        given = [{"ts": ts(2026, 12, 9), "text": "<@%s> :taco:" % A},
                 {"ts": ts(2026, 12, 8), "text": "<@%s> :taco:" % B},
                 {"ts": ts(2026, 12, 10), "text": "<@UCCC> :taco-wave:"}]  # not a :taco:, so C never got one
        p = plan({"me": ME, "now": FRI_5PM, "ious": [], "printer": [A, B, "UCCC"], "printer_channel": "CCEL",
                  "today_messages": ["<@UX> :taco::taco::taco::taco:"], "given": given})  # 1 left today
        got = [(x["post_at_local"][:3], x["user"], x["tacos"]) for x in p["payments"]]
        self.assertEqual(got, [("Fri", "UCCC", 1),
                               ("Sat", B, 2), ("Sat", A, 2), ("Sat", "UCCC", 1),
                               ("Sun", "UCCC", 2), ("Sun", B, 2), ("Sun", A, 1)])

    def test_iou_payment_counts_as_recent(self):
        p = plan({"me": ME, "now": THU_5PM, "printer": [A, B], "printer_channel": "CCEL",
                  "ious": [iou("<@%s> :iou-taco:" % A, ts(2026, 12, 10))],
                  "today_messages": ["<@UX> :taco::taco::taco:"]})  # 2 left: 1 IOU to A, 1 printed
        self.assertEqual([(x["user"], x["thread_ts"] is None) for x in p["payments"]], [(A, False), (B, True)])

    def test_friday_fills_weekend(self):
        p = self.printer(FRI_5PM, today=["<@UX> :taco::taco::taco::taco::taco:"])
        days = {}
        for x in p["payments"]:
            days[x["post_at_local"][:3]] = days.get(x["post_at_local"][:3], 0) + x["tacos"]
        self.assertEqual(days, {"Sat": 5, "Sun": 5})

    def test_other_timezone(self):
        dublin = ZoneInfo("Europe/Dublin")
        fri_5pm = datetime(2026, 12, 11, 17, tzinfo=dublin).timestamp()  # Sat 4am in Sydney
        p = plan({"me": ME, "now": fri_5pm, "ious": [], "today_messages": [], "printer": [A],
                  "printer_channel": "CCEL", "tz": "Europe/Dublin"})
        self.assertEqual(p["today"], "2026-12-11")
        got = [x["post_at_local"] for x in p["payments"]]
        self.assertEqual(got, ["Fri 11 Dec 17:03", "Sat 12 Dec 10:00", "Sun 13 Dec 10:00"])
        self.assertEqual(p["payments"][1]["post_at"], datetime(2026, 12, 12, 10, tzinfo=dublin).timestamp())

    def test_reserved_reduces_budget(self):
        p = plan({"me": ME, "now": FRI_5PM, "ious": [], "today_messages": [], "printer": [A],
                  "printer_channel": "CCEL", "reserved": {"2026-12-12": 5, "2026-12-13": 4}})
        got = [(x["post_at_local"][:3], x["tacos"]) for x in p["payments"]]
        self.assertEqual(got, [("Fri", 5), ("Sun", 1)])

    def test_skips_self(self):
        p = self.printer(THU_5PM, users=(ME, A))
        self.assertEqual([(x["user"], x["tacos"]) for x in p["payments"]], [(A, 5)])


if __name__ == "__main__":
    unittest.main()
