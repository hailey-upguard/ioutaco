import unittest
from datetime import datetime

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

    def test_lookback_three_days(self):
        p = run([iou("<@%s> :iou-taco:" % A, ts(2026, 12, 6)), iou("<@%s> :iou-taco:" % B, ts(2026, 12, 7))])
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


if __name__ == "__main__":
    unittest.main()
