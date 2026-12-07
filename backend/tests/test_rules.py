"""The business rules from the brief (RulesTest.java), against the service modules. Runs on seenly_test_py with the dev seed;
each test rolls back (conftest). Checks that went through Spring MockMvc pages belong to the route tests; where a rule
lives in a service, the service is checked here instead."""
import base64
import io
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from starlette.datastructures import Headers, UploadFile

from seenly import activity, blobs, db, messages, payments, plans, posts, push, resumes, visits, web, wins
from seenly.payments import plus_months
from seenly.web import Problem

ADMIN, STAFF, RAVI = 1, 2, 3  # from the dev seed; Ravi (old code RAVI4821) is on an active Pro plan
STARTER, GROWTH, SIX_MONTH_PRO = 1, 2, 5
ANDROID = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36"


def upload(name, ctype, data):
    return UploadFile(io.BytesIO(data), filename=name, headers=Headers({"content-type": ctype}))


def d64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def ravi_code():
    return db.val("SELECT ref_code FROM students WHERE user_id=%s", RAVI)


def referred(phone):
    return payments.create_student("Test Student", phone + "@x.test", phone, "C", "2", "B", ravi_code())


def rewards(referred_id):
    return db.val("SELECT COUNT(*) FROM referral_rewards WHERE referred_id=%s", referred_id)


def pay(student, plan, amount, months, on):
    payments.record(student, plan, amount, "upi", on, months, None, False, False, ADMIN)


def months_ago(n):
    return plus_months(date.today(), -n)


def pending_post(student, at):
    pid = posts.save(None, student, "t", "body", at, None, ADMIN)
    posts.send_for_approval(pid, ADMIN)
    return pid


def in_days(n):
    return datetime.now() + timedelta(days=n)


def test_referral_reward_only_after_third_payment():
    s = referred("9000011111")
    pay(s, GROWTH, 249, 1, months_ago(2))
    pay(s, GROWTH, 299, 1, months_ago(1))
    assert rewards(s) == 0
    pay(s, GROWTH, 299, 1, date.today())
    assert rewards(s) == 1
    assert db.val("SELECT amount FROM referral_rewards WHERE referred_id=%s", s) == 85  # 10% of 249 + 299 + 299


def test_refunded_payment_never_counts():
    s = referred("9000022222")
    pay(s, GROWTH, 249, 1, months_ago(2))
    pay(s, GROWTH, 299, 1, months_ago(1))
    pay(s, GROWTH, 299, 1, date.today())
    payments.refund(db.val("SELECT MAX(id) FROM payments WHERE student_id=%s", s))
    assert rewards(s) == 0


def test_linkedin_link_means_they_have_an_account():
    assert payments.Profile("student", None, None, None, "new", "linkedin.com/in/x")["linkedinStatus"] == "has_account"
    assert payments.Profile("student", None, None, None, "new", " ")["linkedinStatus"] == "new"


def test_self_referral_is_rejected():
    with pytest.raises(Problem):  # same phone as Ravi, using Ravi's code
        payments.create_student("Ravi Again", "ravi2@x.test", "9876544821", None, None, None, ravi_code())


def test_six_month_plan_counts_only_after_three_months():
    s = referred("9000033333")
    pay(s, SIX_MONTH_PRO, 2499, 6, months_ago(1))
    assert rewards(s) == 0
    payments.check_referral(s, plus_months(date.today(), 2))
    assert db.val("SELECT amount FROM referral_rewards WHERE referred_id=%s", s) == 250


def test_post_state_machine():
    pid = posts.save(None, RAVI, "t", "v1", in_days(2), None, ADMIN)
    with pytest.raises(Problem):  # drafts can't be approved
        posts.approve(pid, RAVI)
    posts.send_for_approval(pid, ADMIN)
    posts.request_changes(pid, RAVI, "shorter please")
    posts.save(pid, RAVI, "t", "v2", in_days(2), None, ADMIN)
    assert posts.get(pid)["status"] == "pending_approval"
    assert db.val("SELECT COUNT(*) FROM post_versions WHERE post_id=%s", pid) == 2
    with pytest.raises(posts.NotFound):  # someone else's post
        posts.approve(pid, 4)


def test_approvals_capped_by_plan():
    s = payments.create_student("Cap Test", "cap@x.test", "9000044444", None, None, None, None)
    pay(s, STARTER, 199, 1, date.today())
    at = in_days(3)
    ids = []
    for i in range(6):
        pid = posts.save(None, s, f"p{i}", "body", at, None, ADMIN)
        posts.send_for_approval(pid, ADMIN)
        ids.append(pid)
    for pid in ids[:5]:
        posts.approve(pid, s)  # no posting key, so each lands on 'failed'; they still count as used
    with pytest.raises(Problem, match="all 5 posts"):
        posts.approve(ids[5], s)


def test_student_gets_the_full_reply_window():
    # Sending a post due in 2 hours would leave no time to reply: refused.
    pid = posts.save(None, RAVI, "t", "body", datetime.now() + timedelta(hours=2), None, ADMIN)
    with pytest.raises(Problem):
        posts.send_for_approval(pid, ADMIN)
    # Due in 3 days: auto-approve is 24h before the post time.
    at = in_days(3).replace(microsecond=0)
    ok = pending_post(RAVI, at)
    assert posts.get(ok)["auto_approve_at"] == at - timedelta(hours=24)


def test_approve_anytime_even_while_changes_are_requested():
    pid = pending_post(RAVI, in_days(3))
    posts.request_changes(pid, RAVI, "fix the opening")
    posts.approve(pid, RAVI)  # allowed; no key in the seed, so it lands on failed after approval
    assert posts.get(pid)["approved_via"] == "student"


def test_silent_posts_auto_approve_but_remarks_hold_them():
    silent = pending_post(RAVI, in_days(3))
    remarked = pending_post(RAVI, in_days(3))
    posts.student_message(remarked, RAVI, "wait, one thing")
    db.run("UPDATE posts SET auto_approve_at=%s WHERE id IN (%s,%s)", datetime.now() - timedelta(minutes=1), silent, remarked)
    posts.auto_approve_due()
    assert posts.get(silent)["approved_via"] == "auto"
    assert posts.get(remarked)["status"] == "pending_approval"


def test_claude_rewrites_need_the_students_own_approval():
    pid = pending_post(RAVI, in_days(3))
    posts.request_changes(pid, RAVI, "mention the hackathon")
    queued = next(r for r in posts.rewrite_queue() if r["id"] == pid)
    assert queued["remarks"] == ["mention the hackathon"]
    posts.rewrite(pid, "new body", ADMIN)
    assert posts.get(pid)["status"] == "pending_approval"
    assert posts.get(pid)["auto_approve_at"] is None  # auto-posting is on for Ravi, but not for Claude's text
    with pytest.raises(Problem):
        posts.rewrite(pid, "again", ADMIN)


def test_auto_posting_off_means_no_deadline():
    db.run("UPDATE students SET auto_approve=FALSE WHERE user_id=%s", RAVI)
    pid = pending_post(RAVI, in_days(3))
    assert posts.get(pid)["auto_approve_at"] is None


def test_staff_approval_needs_a_reason():
    pid = pending_post(RAVI, in_days(3))
    with pytest.raises(Problem):
        posts.approve_for_student(pid, STAFF, " ")
    posts.approve_for_student(pid, STAFF, "WhatsApp, 3 Nov")
    assert posts.get(pid)["approved_via"] == "staff"


def test_tracking_never_records_secrets():
    assert activity.describe({"password": ["hunter2"], "apiKey": ["sk_1"], "_csrf": ["x"], "title": ["Hello"]}) == "title=Hello"


def test_offers_are_worked_out_from_real_data():
    live = {"price": 399, "regular_price": 499, "seats_total": 10, "taken": 3}
    expired = {"price": 399, "regular_price": 499, "offer_ends_on": date.today() - timedelta(days=1)}
    plans.enrich_all([live, expired])
    assert live["now_price"] == 399
    assert live["was_price"] == 499
    assert live["seats_left"] == 7
    assert expired["now_price"] == 499  # offer over: regular price, no strike-through
    assert expired["was_price"] is None


def test_staff_without_payments_access_is_blocked():
    # The page checks themselves are AdminRouter's @Perm (every /admin route must name a module); this is the rule behind them.
    staff = {"id": STAFF, "admin": False, "role": "staff"}
    assert not web.can(staff, "payments")
    assert not web.can(staff, "users")
    assert web.can(staff, "posts")
    assert web.can(staff, "students")


def test_wins_keep_every_score_and_count_streaks():
    wins.share(RAVI, "score", "Sem 4 result", "", "Semester CGPA", "7", "10", [])
    wins.share(RAVI, "score", "Sem 5 result", "", "semester cgpa ", "75%", "100", [])
    history = wins.score_history(wins.list(RAVI))
    assert len(history) == 1  # same metric, any case or spacing
    entries = history[0]["entries"]
    assert len(entries) == 2  # both kept, the old one is not overwritten
    assert entries[1]["delta"] == "5"  # 7/10 = 70%, then 75%
    assert entries[1]["display"] == "75%"

    mon = date(2026, 11, 2)
    week = timedelta(weeks=1)
    assert wins.streak({mon, mon - week, mon - 2 * week}, mon + timedelta(days=3)) == 3
    assert wins.streak({mon - week, mon - 2 * week}, mon + timedelta(days=3)) == 2  # nothing yet this week: still alive
    assert wins.streak({mon - 2 * week}, mon + timedelta(days=3)) == 0

    assert wins.file_problem(upload("cert.pdf", "application/pdf", b"<html>")) == "cert.pdf doesn't look like the file type it says it is."
    assert wins.file_problem(upload("cert.pdf", "application/pdf", b"%PDF-1.7 x")) is None
    # Win files are private: /uploads never serves them
    win = wins.share(RAVI, "certificate", "AWS cert", "", "", "", "", [upload("c.pdf", "application/pdf", b"%PDF-1.7 x")])
    stored = db.val("SELECT path FROM win_files WHERE win_id=%s", win)
    with pytest.raises(posts.NotFound):
        blobs.public_file(stored)
    assert wins.file(db.val("SELECT id FROM win_files WHERE win_id=%s", win), RAVI)["data"] == b"%PDF-1.7 x"
    with pytest.raises(posts.NotFound):  # someone else's
        wins.file(db.val("SELECT id FROM win_files WHERE win_id=%s", win), 4)
    # A public file (a post image) is served there
    blobs.put("t.png", "image/png", True, upload("t.png", "image/png", b"\x01"))
    assert blobs.public_file("t.png").status_code == 200


def test_win_problems_are_tied_to_their_fields():
    assert wins.problems("certificate", "Got my AWS certificate", "", "", "", "", []) == {}
    assert set(wins.problems("score", " ", "", "", "abc", "0", [])) == {"title", "metric", "score", "outOf"}
    assert wins.problems("score", "Sem 5", "", "CGPA", "11", "10", [])["score"] == "Your score can't be more than the total (10)."
    assert wins.problems("score", "Mock test", "", "Mock", "120%", "", [])["score"] == "Your score can't be more than the total (100)."
    assert wins.problems("score", "Mock test", "", "Mock", "75 %", "", []) == {}
    assert wins.problems("score", "Sem", "", "CGPA", "8.255", "10", [])["score"] == "Enter a number, like 75 or 8.2 (up to 2 decimals)."
    assert wins.problems("hack", "Something", "", "", "", "", [])["kind"] == "Pick what kind of win this is."


def test_scores_keep_their_first_spelling_and_total():
    wins.share(RAVI, "score", "Sem 4", "", "Semester CGPA", "7", "10", [])
    wins.share(RAVI, "score", "Sem 5", "", "semester cgpa", "8", "", [])  # no total given: reuses /10
    latest = wins.list(RAVI)[0]
    assert latest["metric"] == "Semester CGPA"
    assert latest["display"] == "8 / 10"
    assert wins.score_history(wins.list(RAVI))[0]["entries"][1]["delta"] == "1"  # 7/10 -> 8/10
    # One with a total, one without: shown, but not compared
    rows = [{"metric": "Mock", "score": Decimal("8.2"), "display": "8.2", "created_at": datetime.now(), "id": 2},
            {"metric": "Mock", "score": Decimal("7.4"), "out_of": Decimal(10), "display": "7.4 / 10", "created_at": datetime.now(), "id": 1}]
    assert wins.score_history(rows)[0]["entries"][1].get("delta") is None


def test_payment_form_recorded_once_and_renewals_keep_the_day():
    s = payments.create_student("Once", "once@x.test", "9000055555", None, None, None, None)
    jan31 = date(2026, 1, 31)
    token = "11111111-1111-1111-1111-111111111111"
    payments.record(s, GROWTH, 299, "upi", jan31, 1, None, False, False, ADMIN, token)
    payments.record(s, GROWTH, 299, "upi", jan31, 1, None, False, False, ADMIN, token)  # double-click
    assert db.val("SELECT COUNT(*) FROM payments WHERE student_id=%s", s) == 1
    assert db.val("SELECT ends_on FROM subscriptions WHERE student_id=%s AND status='active'", s) == date(2026, 2, 28)
    payments.record(s, GROWTH, 299, "upi", date(2026, 2, 20), 1, None, False, False, ADMIN)
    assert db.val("SELECT ends_on FROM subscriptions WHERE student_id=%s AND status='active'", s) == date(2026, 3, 31)
    with pytest.raises(Problem, match="most posts"):
        payments.record(s, 3, 499, "upi", date.today(), 1, None, False, True, ADMIN)


def test_refund_gives_spent_credit_back():
    db.run("INSERT INTO referral_rewards (referrer_id, referred_id, amount, due_on) VALUES (%s,4,85,CURDATE())"
           " ON DUPLICATE KEY UPDATE given_on=NULL, given_payment_id=NULL, referrer_id=VALUES(referrer_id)", RAVI)
    before = payments.credit_due(RAVI)
    paid = payments.record(RAVI, 3, 414, "cash", date.today(), 1, None, True, False, ADMIN)
    assert payments.credit_due(RAVI) == 0
    payments.refund(paid)
    assert payments.credit_due(RAVI) == before


def test_a_post_is_approved_only_once_even_if_tapped_twice():
    s = payments.create_student("Twice", "twice@x.test", "9000066666", None, None, None, None)
    pay(s, GROWTH, 299, 1, date.today())
    pid = pending_post(s, in_days(3))
    stale = posts.get(pid)  # what a second tab or the auto-approve job read a moment ago
    posts.approve(pid, s)
    with pytest.raises(Problem, match="just updated"):
        posts._move(stale, "approved")


def test_birthdays_on_29_feb_are_wished_on_28_feb_in_other_years():
    assert messages.birthday_keys(date(2027, 2, 28)) == ["02-28", "02-29"]
    assert messages.birthday_keys(date(2028, 2, 28)) == ["02-28"]
    assert messages.birthday_keys(date(2028, 2, 29)) == ["02-29"]
    db.run("UPDATE students SET dob=%s WHERE user_id=%s", date(2004, 2, 29), RAVI)
    assert messages.wish_birthdays(date(2027, 2, 28)) == ["Ravi Kumar"]
    assert messages.wish_birthdays(date(2027, 3, 1)) == []
    assert messages.wish_birthdays(date(2027, 2, 28)) == [], "never twice in a year"
    messages.set_birthday_text("Many happy returns, {name}! From team Sync")
    assert messages.wish_birthdays(date(2028, 2, 29)) == ["Ravi Kumar"]
    assert db.val("SELECT COUNT(*) FROM messages WHERE student_id=%s AND body='Many happy returns, Ravi! From team Sync'", RAVI) == 1


def test_chat_read_marks_and_messages_to_everyone():
    messages.from_client(RAVI, "Got placed!")
    assert db.val("SELECT COUNT(*) FROM messages WHERE student_id=%s AND from_client AND read_at IS NULL", RAVI) == 1
    messages.open(RAVI, False, False)  # view-only staff (can't reply) must not clear 'waiting for a reply'
    assert db.val("SELECT COUNT(*) FROM messages WHERE student_id=%s AND read_at IS NULL", RAVI) == 1
    messages.open(RAVI, False, True)
    assert db.val("SELECT COUNT(*) FROM messages WHERE student_id=%s AND read_at IS NULL", RAVI) == 0
    assert resumes.problem(upload("cv.pdf", "application/pdf", b"%PDF-1.7 x")) is None
    assert resumes.problem(upload("cv.pdf", "application/pdf", b"<html>")) == "That file doesn't look like a PDF or Word file."
    n = messages.broadcast("all", ADMIN, "Hi all")
    assert n == db.val("SELECT COUNT(*) FROM students WHERE cancelled_on IS NULL")
    assert messages.broadcast("active", ADMIN, "Plan holders") <= n
    assert any(m["body"] == "Hi all" for m in messages.open(RAVI, True, True))


def test_a_scheduled_message_goes_out_once_at_its_time_and_can_be_edited_until_then():
    with pytest.raises(Problem):
        messages.schedule(None, "all", "Happy Diwali!", datetime.now() - timedelta(minutes=1), ADMIN)
    messages.schedule(None, "all", "Happy Diwali!", in_days(1), ADMIN)
    mid = db.val("SELECT MAX(id) FROM scheduled_messages")
    messages.schedule(mid, "all", "Happy Diwali from Sync!", in_days(1), ADMIN)
    assert messages.send_due() == 0  # not due yet
    db.run("UPDATE scheduled_messages SET send_at=%s WHERE id=%s", datetime.now() - timedelta(minutes=1), mid)
    assert messages.send_due() == 1
    assert messages.send_due() == 0  # never twice
    assert db.val("SELECT COUNT(*) FROM messages WHERE student_id=%s AND body='Happy Diwali from Sync!'", RAVI) == 1
    assert db.val("SELECT sent_count FROM scheduled_messages WHERE id=%s", mid) >= 2
    with pytest.raises(Problem):
        messages.schedule(mid, "all", "too late", in_days(1), ADMIN)
    with pytest.raises(Problem):
        messages.unschedule(mid)


def test_push_encryption_matches_the_rfc8291_test_vector():
    as_key = push.private_key(d64("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"))
    assert push.raw(as_key.public_key()) == d64("BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8")
    out = push.encrypt("When I grow up, I want to be a watermelon".encode(),
                       d64("BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"),
                       d64("BTBZMqHH6r4Tts7J_aSIgg"), as_key, d64("DGv6ra1nlYgDCS1FRnbzlw"))
    # Appendix A gives the 86-byte header and the ciphertext separately; the body is the two, byte for byte.
    header = d64("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8")
    sealed = d64("8pfeW0KbunFT06SuDKoJH9Ql87S1QUrdirN6GcG7sFz1y1sqLgVi1VhjVkHsUoEsbI_0LpXMuGvnzQ")
    assert out == header + sealed


def test_vapid_token_is_signed_by_the_key_browsers_subscribe_with():
    h, c, sig = push.jwt("https://fcm.googleapis.com").split(".")
    raw_sig = d64(sig)
    der = encode_dss_signature(int.from_bytes(raw_sig[:32], "big"), int.from_bytes(raw_sig[32:], "big"))
    push.public_key(d64(push.public_key())).verify(der, f"{h}.{c}".encode(), ec.ECDSA(hashes.SHA256()))  # raises if bad
    assert '"aud":"https://fcm.googleapis.com"' in d64(c).decode()


def test_team_can_see_who_has_seen_a_message_to_many_clients():
    def batch():
        return next(m for m in messages.scheduled() if m["body"] == "Exam week: good luck!")
    n = messages.broadcast("all", ADMIN, "Exam week: good luck!")
    assert batch()["seen"] == 0
    assert len(batch()["recipients"]) == n
    messages.open(RAVI, True, True)  # Ravi opens his chat
    assert batch()["seen"] == 1
    messages.open(RAVI, False, True)  # the team opening the chat doesn't count as Ravi seeing it
    assert batch()["seen"] == 1


def test_push_only_goes_to_real_push_services():
    for ok in ["https://fcm.googleapis.com/fcm/send/abc", "https://web.push.apple.com/QK2l", "https://updates.push.services.mozilla.com/wpush/v2/x",
               "https://wns2-par02p.notify.windows.com/w/?token=x", "https://fcm.googleapis.com:443/fcm/send/abc"]:
        assert push.allowed_endpoint(ok), ok
    for bad in ["https://127.0.0.1/x", "https://internal-host:8443/x", "http://fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x",
                "https://fcm.googleapis.com.evil.test/x", "https://user@fcm.googleapis.com/x", "https://evilpush.apple.com.x.test/",
                "https://169.254.169.254/latest", "not a url"]:
        assert not push.allowed_endpoint(bad), bad
    with pytest.raises(Problem):
        push.subscribe(RAVI, "https://10.0.0.5/x", "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4",
                       "BTBZMqHH6r4Tts7J_aSIgg")


def test_deactivated_people_get_no_push_on_their_old_devices():
    db.run("INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth) VALUES (%s, 'https://fcm.googleapis.com/fcm/send/old-phone', 'x', 'y')", STAFF)
    db.run("UPDATE users SET active=FALSE WHERE id=%s", STAFF)
    assert push.send(STAFF, "Sync", "Message from Ravi: hi", "/admin/messages/3") == 0


def test_referral_codes_come_from_the_user_id_not_the_phone():
    code = ravi_code()
    assert code == "RAVI" + str((RAVI * 7919 + 4271) % 9000 + 1000)
    assert "4821" not in code
    s = payments.create_student("Asha K", "asha@x.test", "9000099999", None, None, None, None)
    assert "9999" not in db.val("SELECT ref_code FROM students WHERE user_id=%s", s)
    # Links shared before the change still work
    via_old = payments.create_student("Old Link", "old@x.test", "9000088888", None, None, None, "RAVI4821")
    assert db.val("SELECT referred_by FROM students WHERE user_id=%s", via_old) == RAVI


def test_referral_open_and_plan_views_are_logged_and_join_the_enquiry():
    vid = "0123456789abcdef0123456789abcdef"
    assert visits.referral_click(vid, RAVI, "127.0.0.1", ANDROID)
    click = db.row("SELECT * FROM visits WHERE visitor=%s AND kind='ref_click'", vid)
    assert click["referrer_id"] == RAVI
    assert click["browser"] == "Chrome on Android"
    visits.plan_views(vid, RAVI, "/pricing", ["Growth:42:1", "Nope:9:0", "Starter:abc:0"], ANDROID)
    views = db.rows("SELECT plan, secs, tapped, referrer_id FROM visits WHERE visitor=%s AND kind='plan_view'", vid)
    assert len(views) == 1  # unknown plan and bad seconds dropped
    assert (views[0]["plan"], views[0]["secs"], views[0]["referrer_id"]) == ("Growth", 42, RAVI)
    db.run("INSERT INTO enquiries (name, phone, email, visitor, referral_code) VALUES ('V', '9000077777', 'v@x.test', %s, %s)", vid, ravi_code())
    opens = visits.clicks_for(RAVI)
    assert opens[0]["plans"] == "Growth 42s (tapped)"
    assert opens[0]["enquiry_id"] is not None


def test_browser_names():
    assert visits.browser("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1") == "Safari on iPhone"
    assert visits.browser("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36 Edg/130.0") == "Edge on Windows"
    assert visits.browser("Mozilla/5.0 (Macintosh; Intel Mac OS X 14.0; rv:131.0) Gecko/20100101 Firefox/131.0") == "Firefox on Mac"
    assert visits.browser(None) is None


def test_crawlers_and_repeats_dont_inflate_referral_opens():
    def opens():
        return db.val("SELECT COUNT(*) FROM visits WHERE referrer_id=%s AND kind='ref_click'", RAVI)
    assert not visits.referral_click(visits.new_visitor(), RAVI, "127.0.0.1", "WhatsApp/2.24.1 A")
    assert not visits.referral_click(visits.new_visitor(), RAVI, "127.0.0.1", "LinkedInBot/1.0 (compatible; Mozilla/5.0)")
    assert opens() == 0
    assert visits.referral_click(visits.new_visitor(), RAVI, "127.0.0.1", ANDROID)  # no cookies, twice from one IP
    assert not visits.referral_click(visits.new_visitor(), RAVI, "127.0.0.1", ANDROID)
    assert opens() == 1


def test_beacons_from_tab_switches_add_up_in_one_row_without_ip():
    vid = "a" * 32
    visits.plan_views(vid, RAVI, "/pricing", ["Growth:12:0"], ANDROID)
    visits.plan_views(vid, None, "/pricing", ["Growth:8:1"], ANDROID)
    rows = db.rows("SELECT secs, tapped, referrer_id, ip FROM visits WHERE visitor=%s", vid)
    assert len(rows) == 1
    assert rows[0]["secs"] == 20
    assert rows[0]["tapped"]
    assert rows[0]["referrer_id"] == RAVI
    assert rows[0]["ip"] is None


def test_an_open_is_credited_only_with_what_followed_under_that_clients_code():
    vid = "b" * 32
    visits.referral_click(vid, RAVI, "10.0.0.1", ANDROID)
    visits.plan_views(vid, RAVI, "/pricing", ["Starter:9:0"], ANDROID)
    visits.referral_click(vid, 4, "10.0.0.1", ANDROID)  # then opens Priya's link
    visits.plan_views(vid, 4, "/", ["Growth:30:1"], ANDROID)
    priya = db.val("SELECT ref_code FROM students WHERE user_id=4")
    db.run("INSERT INTO enquiries (name, phone, email, visitor, referral_code) VALUES ('V', '9000066666', 'w@x.test', %s, %s)", vid, priya)
    ravi = visits.clicks_for(RAVI)[0]
    assert ravi["plans"] == "Starter 9s"
    assert ravi["enquiry_id"] is None
    p = visits.clicks_for(4)[0]
    assert p["plans"] == "Growth 30s (tapped)"
    assert p["enquiry_id"] is not None


def test_a_sign_up_through_the_link_is_credited():
    vid = "c" * 32
    visits.referral_click(vid, RAVI, "10.0.0.2", ANDROID)
    s = payments.create_student("Sign Up", "su@x.test", "9000055555", None, None, None, ravi_code())
    db.run("UPDATE students SET visitor=%s WHERE user_id=%s", vid, s)
    assert visits.clicks_for(RAVI)[0]["student_id"] == s
