import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from allocate import TZ, dates, plan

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

    def test_reaction_costs_one_per_mention_or_one_for_author(self):
        reactions = [
            {"author": A, "text": "<@%s> <@%s|Bee> :taco: shipped it" % (B, "UCCC")},
            {"author": A, "text": "<@%s> thanks" % ME},
            {"author": B, "text": "we shipped it"},
            {"author": ME, "text": "my own news"},
        ]
        p = plan({"me": ME, "now": THU_5PM, "ious": [], "today_messages": [], "today_reactions": reactions})
        self.assertEqual(p["used_today"], 3)

    def test_manager_allowance_of_ten(self):
        p = plan({"me": ME, "now": FRI_5PM, "allowance": 10, "today_messages": ["<@UX> :taco::taco:"],
                  "ious": [iou("<@%s> %s" % (A, ":iou-taco:" * 12), ts(2026, 12, 10))]})
        self.assertEqual(p["left_today"], 8)
        got = [(x["tacos"], x["post_at_local"][:3]) for x in p["payments"]]
        self.assertEqual(got, [(10, "Sat"), (2, "Sun")])  # blocks of 10; 10 doesn't fit in today's 8

    def test_no_allowance_means_five(self):
        self.assertEqual(run([])["left_today"], 5)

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
        self.assertEqual(p["payments"][0]["message"], "<@%s> :taco:" % A)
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


C = "UCCC"
TEN_DAYS = [THU_5PM + 86400 * offset for offset in range(10)]


def message(author, text, at, channel="CCEL"):
    return {"channel": channel, "ts": at, "author": author, "text": text}


def react(candidates, now=THU_5PM, today=(), recent_messages=(), recent_reactions=(), people=(A, B, C), reserved=None,
          ious=()):
    return plan({"me": ME, "now": now, "ious": list(ious), "today_messages": list(today), "reactor": list(people),
                 "candidates": list(candidates), "recent_messages": list(recent_messages),
                 "recent_reactions": list(recent_reactions), "reserved": reserved or {}})


def reacted_users(p):
    return [user for reaction in p["reactions"] for user in reaction["users"]]


class ReactorTest(unittest.TestCase):
    def test_window_holds_two_workdays(self):
        windows = {
            14: "2026-12-10",  # Mon: Fri-Mon
            15: "2026-12-13",  # Tue: Mon-Tue
            16: "2026-12-14",
            17: "2026-12-15",
            18: "2026-12-16",
            19: "2026-12-16",  # Sat: Thu-Sat
            20: "2026-12-16",  # Sun: Thu-Sun
        }
        for day, after in windows.items():
            got = dates(datetime(2026, 12, day, 17, tzinfo=TZ).timestamp())
            self.assertEqual(got["candidates_after"], after, day)
        self.assertEqual(dates(datetime(2026, 12, 14, 17, tzinfo=TZ).timestamp())["recent_after"], "2026-12-09")

    def test_recent_window_covers_candidate_window(self):
        for day in range(14, 21):
            got = dates(datetime(2026, 12, day, 17, tzinfo=TZ).timestamp())
            self.assertLessEqual(got["recent_after"], got["candidates_after"], day)

    def test_never_reacts_to_my_own_messages(self):
        candidates = [
            message(ME, "<@%s> :taco:" % A, ts(2026, 12, 10, 9)),
            message(ME, "<@%s> :taco: paying off my IOU" % A, ts(2026, 12, 10, 10)),
            message(ME, "<@%s> :iou-taco:" % B, ts(2026, 12, 10, 11)),
        ]
        p = react(candidates, people=(A, B))
        self.assertEqual(p["reactions"], [])

    def test_reacts_to_message_and_reports_it(self):
        link = "https://example.slack.com/archives/CCEL/p1"
        candidate = dict(message("UX", "<@%s> shipped it" % A, ts(2026, 12, 10, 9)), permalink=link)
        p = react([candidate], people=(A,))
        self.assertEqual(p["reactions"], [{"channel": "CCEL", "ts": ts(2026, 12, 10, 9), "author": "UX",
                                           "permalink": link, "users": [A], "tacos": 1,
                                           "posted_local": "Thu 10 Dec 09:00"}])
        self.assertEqual(p["unspent_today"], 4)

    def test_reactions_follow_reactor_order(self):
        people = [A, B, C, "UDDD", "UEEE"]
        candidates = [message("UX", "<@%s> nice" % user, ts(2026, 12, 10, hour))
                      for hour, user in enumerate(people, start=8)]
        recent = ["<@%s> :taco::taco:" % C, "<@%s> :taco:" % A]
        for now in TEN_DAYS:
            before_search = react([], now=now, people=people, recent_messages=recent)["reactor_order"]
            p = react(candidates, now=now, people=people, recent_messages=recent)
            self.assertEqual(p["reactor_order"], before_search)
            self.assertEqual([reaction["users"][0] for reaction in p["reactions"]], before_search)
            self.assertEqual(before_search[-2:], [A, C])

    def test_searching_in_reactor_order_gives_a_prefix_of_the_full_plan(self):
        people = [A, B, C, "UDDD", "UEEE", "UFFF"]
        mentioned = [(A,), (A, B), (B,), (C, "UDDD"), (C,), ("UDDD",), ("UEEE", "UFFF"), ("UFFF",), ("UEEE", "UOUT")]
        candidates = [(users, message("UX", " ".join("<@%s>" % user for user in users) + " nice",
                                      ts(2026, 12, 10, hour)))
                      for hour, users in enumerate(mentioned, start=8)]
        for now in TEN_DAYS:
            full = react([candidate for _, candidate in candidates], now=now, people=people)
            order = full["reactor_order"]
            for searched_count in range(1, len(order) + 1):
                searched = set(order[:searched_count])
                partial = react([candidate for users, candidate in candidates if searched & set(users)],
                                now=now, people=people)
                self.assertEqual(partial["reactions"], full["reactions"][:len(partial["reactions"])])
                if partial["unspent_today"] == 0:
                    self.assertEqual(partial["reactions"], full["reactions"])

    def test_budget_for_reactions_before_any_candidates(self):
        owed_five = iou("<@%s> %s" % (A, ":iou-taco:" * 5), ts(2026, 12, 9))
        p = react([], ious=[owed_five])
        self.assertEqual(p["unspent_today"], 0)
        owed_three = iou("<@%s> %s" % (A, ":iou-taco:" * 3), ts(2026, 12, 9))
        self.assertEqual(react([], ious=[owed_three], reserved={"2026-12-10": 1})["unspent_today"], 1)

    def test_reactions_spend_what_iou_payments_leave(self):
        candidates = [message(A, "news", ts(2026, 12, 10, 9)),
                      message(B, "news", ts(2026, 12, 10, 10)),
                      message(C, "news", ts(2026, 12, 10, 11))]
        p = react(candidates, ious=[iou("<@%s> :iou-taco::iou-taco::iou-taco:" % A, ts(2026, 12, 9))])
        self.assertEqual(sum(payment["tacos"] for payment in p["payments"]), 3)
        self.assertEqual(sum(reaction["tacos"] for reaction in p["reactions"]), 2)
        self.assertEqual(p["unspent_today"], 0)

    def test_skips_message_that_mentions_only_me(self):
        p = react([message(A, "<@%s> thanks" % ME, ts(2026, 12, 10, 9))], people=(A,))
        self.assertEqual(p["reactions"], [])
        self.assertEqual(p["unspent_today"], 5)

    def test_only_messages_whose_recipients_are_all_listed(self):
        reacted = message(A, "news", ts(2026, 12, 10, 10))
        candidates = [
            message("UX", "<@%s> <@UOUT> nice" % A, ts(2026, 12, 10, 9)),
            message(ME, "my news", ts(2026, 12, 10, 8)),
            message("UX", "<@%s> ty" % ME, ts(2026, 12, 10, 11)),
            reacted,
            message("UX", "<@%s> <@%s> nice" % (B, ME), ts(2026, 12, 10, 12)),
        ]
        p = react(candidates, recent_reactions=[reacted], people=(A, B))
        self.assertEqual(reacted_users(p), [B])

    def test_fewest_recent_tacos_first(self):
        candidates = [message("UX", "<@%s> nice" % A, ts(2026, 12, 10, 9)),
                      message("UX", "<@%s> nice" % B, ts(2026, 12, 10, 10))]
        for now in TEN_DAYS:
            p = react(candidates, now=now, today=["<@UX> :taco::taco::taco::taco:"], people=(A, B),
                      recent_messages=["<@%s> :taco:" % A])
            self.assertEqual(reacted_users(p), [B])

    def test_fewest_recent_tacos_counts_my_reactions(self):
        candidates = [message("UX", "<@%s> nice" % A, ts(2026, 12, 10, 9)),
                      message("UX", "<@%s> nice" % B, ts(2026, 12, 10, 10))]
        earlier = message("UX", "<@%s> well done" % A, ts(2026, 12, 8))
        for now in TEN_DAYS:
            p = react(candidates, now=now, today=["<@UX> :taco::taco::taco::taco:"], people=(A, B),
                      recent_reactions=[earlier])
            self.assertEqual(reacted_users(p), [B])

    def test_one_taco_per_person_per_run(self):
        candidates = [
            message(A, "news", ts(2026, 12, 10, 9)),
            message("UX", "<@%s> nice" % A, ts(2026, 12, 10, 10)),
            message(B, "news", ts(2026, 12, 10, 11)),
            message("UX", "<@%s> <@%s> nice" % (A, B), ts(2026, 12, 10, 12)),
        ]
        for now in TEN_DAYS:
            p = react(candidates, now=now, people=(A, B))
            self.assertEqual(sorted(reacted_users(p)), [A, B])
            self.assertEqual(p["unspent_today"], 3)

    def test_multi_recipient_message_must_fit_budget(self):
        candidates = [message("UX", "<@%s> <@%s> nice" % (A, B), ts(2026, 12, 10, 9)),
                      message(B, "news", ts(2026, 12, 10, 10))]
        for now in TEN_DAYS:
            p = react(candidates, now=now, today=["<@UX> :taco::taco::taco::taco:"], people=(A, B))
            self.assertEqual(reacted_users(p), [B])
            self.assertEqual(p["unspent_today"], 0)

    def test_friday_spends_today_only_after_reserved(self):
        people = ["U%d" % n for n in range(7)]
        candidates = [message(user, "news", ts(2026, 12, 11, hour)) for hour, user in enumerate(people, start=8)]
        p = react(candidates, now=FRI_5PM, people=people, reserved={"2026-12-11": 2})
        self.assertEqual(sum(reaction["tacos"] for reaction in p["reactions"]), 3)
        self.assertEqual(p["payments"], [])

    def test_allowance_sets_reactor_budget(self):
        people = ["U%d" % n for n in range(9)]
        candidates = [message(user, "news", ts(2026, 12, 10, hour)) for hour, user in enumerate(people, start=8)]
        data = {"me": ME, "now": THU_5PM, "allowance": 10, "ious": [], "today_messages": [], "reactor": people}
        self.assertEqual(plan(dict(data, candidates=[]))["unspent_today"], 10)
        p = plan(dict(data, candidates=candidates))
        self.assertEqual(sum(reaction["tacos"] for reaction in p["reactions"]), 9)
        self.assertEqual(p["unspent_today"], 1)

    def test_same_plan_for_same_user_and_day_in_any_input_order(self):
        candidates = [message(user, "news %d" % hour, ts(2026, 12, 10, hour))
                      for hour, user in enumerate([A, B, C, A, B, C], start=8)]
        first = react(candidates, people=(A, B, C))
        again = react(list(reversed(candidates)), people=(C, B, A))
        self.assertEqual(first["reactions"], again["reactions"])
        plans = {tuple(reaction["ts"] for reaction in react(candidates, now=now)["reactions"]) for now in TEN_DAYS}
        self.assertGreater(len(plans), 1)


if __name__ == "__main__":
    unittest.main()
