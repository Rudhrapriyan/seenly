"""The public site (PublicController.java): home, try, pricing, how it works, FAQ, privacy, terms, the enquiry form,
the referral link /r/CODE, the plan-view beacon, robots.txt and sitemap.xml. /healthz lives in main.py."""
import json
import re

from fastapi import APIRouter, Cookie, Form, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response

from .. import activity, config, db, mailer, payments, plans, visits
from ..web import Problem, go

r = APIRouter()
raw = APIRouter()

FAQ_TOPICS = ["Getting started", "Your posts", "LinkedIn and privacy", "Plans and payment", "Referrals"]


def _faq(topic, q, a):
    return dict(topic=topic, q=q, a=a)


FAQS = [
    _faq("Your posts", "Do you post without asking me?", "Every post lands on your calendar first, at least 24 hours before it goes out. Approve it, or tell us what to change. If you don't reply by the deadline we post it as planned, so a busy week doesn't stop you. Leave a remark and it waits for you. You can also switch automatic posting off."),
    _faq("LinkedIn and privacy", "Do I give you my LinkedIn login?", "Only if you want to. Most clients connect LinkedIn once, from a link we send them, on their own phone; it works like \"Sign in with LinkedIn\" on any app. If you'd rather we handle your profile directly, you can save your LinkedIn email and password on your profile page. It's stored encrypted and only the team members handling your account can see it. You can change or remove it any time, and changing your LinkedIn password cuts off our access straight away."),
    _faq("Getting started", "Is this only for students?", "No. We work with college students and working professionals. Students usually want internships and placements; professionals want their next role, clients, or a name in their field."),
    _faq("Getting started", "I don't have a LinkedIn account yet. Can you help?", "Yes. On the onboarding call you create the account yourself, on your own phone, in two minutes. Then we write the whole profile with you: headline, about section, experience and skills. The Fresh start plan covers this."),
    _faq("Your posts", "What do you write about?", "Your real work: projects, internships, launches, promotions, certifications, talks, and what you learned. You fill a short form and we turn it into posts that sound like you."),
    _faq("Your posts", "What if I have nothing new to post this month?", "That's normal. We write about your field and your goal instead: what you're learning, your take on a trend, lessons from past work. Every post still points at what you want, whether that's a placement, a job switch or clients. You turn this on in your onboarding form."),
    _faq("Your posts", "How many posts a month?", "Starter is 5 and Growth is 10. Want more? Add 5 posts a month to any plan. 15 is the most we schedule for anyone, so your feed never looks like spam."),
    _faq("Plans and payment", "How do I pay?", "In person, by cash or UPI. We start your plan the day you pay and send your login by email."),
    _faq("Plans and payment", "Can I change plans or stop?", "Yes. Plans are month to month, except the 6-month plan. Tell us before your renewal date."),
    _faq("Referrals", "How does the referral offer work?", "Share your link from your dashboard. Your friend gets ₹50 off their first month. Once they stay 3 months you get 10% of their first 3 payments as credit on your next payment."),
    _faq("Getting started", "Which branches or jobs?", "Any. Students from any branch and year, and professionals in tech, finance, design, sales, healthcare and more. If you've built, shipped, learned or won something, there's a post in it."),
]

EMPTY = dict(name="", phone="", email="", segment="student", college="", year="", branch="", company="", jobTitle="",
             experience="", linkedinStatus="has_account", linkedinUrl="", planId=None, referralCode="", message="", website="")


def common():
    """The @ModelAttributes every public page gets: plans, addon, and the one live offer worth shouting about
    (limited seats first, then a dated offer)."""
    ps = plans.for_sale()
    live = [p for p in ps if p["offer_live"] and not p["sold_out"]]
    live.sort(key=lambda p: p["seats_left"] is None)  # stable, like Java's sorted()
    return dict(plans=ps, addon=dict(posts=payments.addon_posts(), price=payments.addon_price()), offer=live[0] if live else None)


def blank_form(ref):
    return dict(EMPTY) if ref is None or not re.fullmatch(r"[A-Za-z]{1,20}\d{4}\d*", ref) else {**EMPTY, "referralCode": ref.upper()}


def ld(*blocks):
    """JSON-LD for a <script> tag. "</" is escaped so text can never close the tag early."""
    return json.dumps(blocks[0] if len(blocks) == 1 else list(blocks), ensure_ascii=False, separators=(",", ":"),
                      default=str).replace("</", "<\\/")


def organization():
    b = config.BASE_URL
    return {"@context": "https://schema.org", "@type": "Organization", "name": "Sync", "url": b, "logo": b + "/img/logo.png",
            "description": "LinkedIn post writing and profile setup for college students and working professionals in India.",
            "address": {"@type": "PostalAddress", "addressLocality": "Chennai", "addressCountry": "IN"}, "areaServed": "IN"}


def service(ps):
    b = config.BASE_URL
    offers = [{"@type": "Offer", "name": p["name"], "price": str(p["now_price"]), "priceCurrency": "INR",
               "description": f"{p['posts_per_month']} posts a month for {p['months']} month(s)", "url": b + "/pricing"}
              for p in ps if not p["sold_out"]]
    return {"@context": "https://schema.org", "@type": "Service", "name": "LinkedIn post writing for students and professionals",
            "serviceType": "LinkedIn ghostwriting", "provider": {"@type": "Organization", "name": "Sync", "url": b},
            "areaServed": {"@type": "Country", "name": "India"},
            "audience": [{"@type": "EducationalAudience", "educationalRole": "student"}, {"@type": "Audience", "audienceType": "Working professionals"}],
            "offers": offers}


def breadcrumb(name, path):
    b = config.BASE_URL
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": b + "/"},
        {"@type": "ListItem", "position": 2, "name": name, "item": b + path}]}


# ---------- referral link and the plan-view beacon ----------

def visitor_cookie(res, visitor):
    """Readable by site.js, which makes one itself for visitors who didn't come through /r/."""
    res.set_cookie(visits.COOKIE, visitor, max_age=365 * 24 * 3600, path="/", httponly=False)


@raw.get("/r/{code}")
def referral(code: str, request: Request, seenly_ref: str | None = Cookie(None)):
    """Shareable referral link. Logs the open (browser, rough location), remembers the code for 30 days,
    and opens the enquiry form with it filled in. Old phone-based codes still work and land on the new one."""
    had = seenly_ref
    asked = code.strip().upper()
    row = db.row("SELECT user_id, ref_code, old_ref_code FROM students WHERE ref_code=%s OR old_ref_code=%s ORDER BY ref_code=%s DESC LIMIT 1",
                 asked, asked, asked)
    if not row:
        return RedirectResponse("/", 302)
    referrer, c = row["user_id"], row["ref_code"]
    res = RedirectResponse(f"/?ref={c}#enquire", 302)
    visitor = request.cookies.get(visits.COOKIE)
    if not visits.valid(visitor):
        visitor = visits.new_visitor()
        visitor_cookie(res, visitor)
    # Once per visitor: reloads and repeat opens from the same browser (cookie set before or after the code change)
    # don't inflate the count the client sees. Crawlers and same-IP repeats are dropped by Visits.
    if c != had and (had is None or had != row["old_ref_code"]) \
            and visits.referral_click(visitor, referrer, request.client.host if request.client else None, request.headers.get("user-agent")):
        db.run("UPDATE students SET ref_clicks=ref_clicks+1 WHERE user_id=%s", referrer)
        activity.log(None, referrer, "referralClick", "referrals", referrer, None, None)
    res.set_cookie("seenly_ref", c, max_age=30 * 24 * 3600, path="/", httponly=True)
    return res


@r.post("/t")
def track(request: Request, page: str | None = Form(None), v: list[str] = Form([]), seenly_ref: str | None = Cookie(None)):
    """site.js beacon when a page with plans is left: v=Growth:42:1 (plan, seconds on screen, tapped)."""
    visitor = request.cookies.get(visits.COOKIE)
    if not visits.valid(visitor) or not v:
        return Response(status_code=200)
    referrer = None if seenly_ref is None else \
        db.val("SELECT user_id FROM students WHERE ref_code=%s OR old_ref_code=%s", seenly_ref, seenly_ref)
    visits.plan_views(visitor, referrer, page, v, request.headers.get("user-agent"))
    return Response(status_code=200)


# ---------- pages ----------

@r.get("/")
def home(ref: str | None = None, seenly_ref: str | None = Cookie(None)):
    c = common()
    reviews = db.rows("SELECT rating, body, shown_as FROM testimonials WHERE status='approved' ORDER BY approved_at DESC LIMIT 6")
    return dict(c, faqs=FAQS[:4], reviews=reviews, form=blank_form(ref if ref is not None else seenly_ref),
                jsonLd=ld(organization(), service(c["plans"])))


@r.get("/try")
def tryPage(ref: str | None = None, seenly_ref: str | None = Cookie(None)):
    # Pre-filled so the enquiry email shows the lead came from the Try page.
    f = {**blank_form(ref if ref is not None else seenly_ref), "message": "Came from /try. "}
    return dict(common(), form=f, jsonLd=ld(breadcrumb("Try Sync", "/try")))


@r.get("/pricing")
def pricing():
    c = common()
    return dict(c, jsonLd=ld(service(c["plans"]), breadcrumb("Pricing", "/pricing")))


@r.get("/how-it-works")
def how():
    return dict(common(), jsonLd=ld(breadcrumb("How it works", "/how-it-works")))


@r.get("/faq")
def faq():
    qs = [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in FAQS]
    return dict(common(), faqs=FAQS, topics=FAQ_TOPICS,
                jsonLd=ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": qs}, breadcrumb("FAQ", "/faq")))


@r.get("/privacy")
def privacy():
    return common()


@r.get("/terms")
def terms():
    return common()


@r.get("/enquire")
def enquireForm(ref: str | None = None, seenly_ref: str | None = Cookie(None)):
    return dict(common(), form=blank_form(ref if ref is not None else seenly_ref), jsonLd=ld(breadcrumb("Talk to us", "/enquire")))


def _trim(s):
    return None if s is None or not s.strip() else s.strip()


def _nz(s):
    return "-" if s is None or not s.strip() else s.strip()


def _len(s):
    return 0 if s is None else len(s)


def validate(f):
    if not f["name"] or not f["name"].strip() or len(f["name"]) > 100:
        return "Please enter your name."
    digits = re.sub(r"\D", "", f["phone"] or "")
    if len(digits) < 10 or len(digits) > 13:
        return "Please enter a valid WhatsApp number."
    if not f["email"] or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", f["email"].strip()) or len(f["email"]) > 150:
        return "Please enter a valid email."
    if _len(f["college"]) > 150 or _len(f["branch"]) > 100 or _len(f["year"]) > 10 or _len(f["referralCode"]) > 30 \
            or _len(f["company"]) > 150 or _len(f["jobTitle"]) > 150 or _len(f["experience"]) > 20:
        return "One of the fields is too long."
    if _len(f["linkedinUrl"]) > 0 and not re.fullmatch(r"(?i)(https?://)?([a-z]{2,3}\.)?linkedin\.com/.+", f["linkedinUrl"].strip()):
        return "That LinkedIn link doesn't look right. It should look like linkedin.com/in/your-name."
    if _len(f["message"]) > 2000:
        return "Please keep the message under 2000 characters."
    return None


@r.post("/enquire")
def enquire(request: Request, name: str = Form(""), phone: str = Form(""), email: str = Form(""), segment: str = Form("student"),
            college: str = Form(""), year: str = Form(""), branch: str = Form(""), company: str = Form(""), jobTitle: str = Form(""),
            experience: str = Form(""), linkedinStatus: str = Form("has_account"), linkedinUrl: str = Form(""), planId: str = Form(""),
            referralCode: str = Form(""), message: str = Form(""), website: str = Form("")):
    f = dict(name=name, phone=phone, email=email, segment=segment, college=college, year=year, branch=branch, company=company,
             jobTitle=jobTitle, experience=experience, linkedinStatus=linkedinStatus, linkedinUrl=linkedinUrl,
             planId=int(planId) if planId.isdigit() else None, referralCode=referralCode, message=message, website=website)
    return _enquire(f, request.cookies.get(visits.COOKIE))


def _enquire(f, visitor):
    # Honeypot: real people never see the "website" field. Pretend it worked.
    if f["website"] and f["website"].strip():
        return go("/enquire?sent")
    error = validate(f)
    if error:
        raise Problem(error)
    phone = re.sub(r"\D", "", f["phone"])
    pro = f["segment"] == "professional"
    # A link means they have an account, even if "starting from scratch" was ticked (the form only hides the link box).
    fresh = f["linkedinStatus"] == "new" and _trim(f["linkedinUrl"]) is None
    # Only a plan that exists (a tampered form would otherwise hit the foreign key and show an error page).
    plan_id = f["planId"] if f["planId"] is not None and db.val("SELECT COUNT(*) FROM plans WHERE id=%s", f["planId"]) > 0 else None
    eid = db.run("""
        INSERT INTO enquiries (name, phone, email, segment, college, year, branch, company, job_title, experience,
          linkedin_status, linkedin_url, plan_id, referral_code, message, visitor)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                 f["name"].strip(), phone, f["email"].strip().lower(), "professional" if pro else "student",
                 None if pro else _trim(f["college"]), None if pro else _trim(f["year"]), None if pro else _trim(f["branch"]),
                 _trim(f["company"]) if pro else None, _trim(f["jobTitle"]) if pro else None, _trim(f["experience"]) if pro else None,
                 "new" if fresh else "has_account", _trim(f["linkedinUrl"]), plan_id,
                 None if _trim(f["referralCode"]) is None else f["referralCode"].strip().upper(), _trim(f["message"]),
                 visitor if visits.valid(visitor) else None)
    plan = "-" if plan_id is None else (db.val("SELECT name FROM plans WHERE id=%s", plan_id) or "-")
    who = (f"{_nz(f['jobTitle'])} at {_nz(f['company'])}, {_nz(f['experience'])} experience" if pro
           else f"{_nz(f['college'])}, year {_nz(f['year'])}, {_nz(f['branch'])}")
    name = f["name"].strip()
    mailer.notify_admins("enquiry", f"New enquiry: {name} ({'professional' if pro else 'student'})",
                         f"New enquiry\n\nName: {name}\nPhone: {phone}\nEmail: {f['email'].strip()}"
                         f"\n{'Working professional: ' if pro else 'Student: '}{who}"
                         f"\nLinkedIn: {'starting from scratch' if fresh else _nz(f['linkedinUrl'])}"
                         f"\nPlan: {plan}\nReferral code: {_nz(f['referralCode'])}\n\n{_nz(f['message'])}",
                         f"/admin/enquiries/{eid}")
    return go("/enquire?sent")


# ---------- crawlers ----------

@raw.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return ("User-agent: *\nDisallow: /app\nDisallow: /admin\nDisallow: /login\nDisallow: /set-password\nDisallow: /notifications\n"
            f"Disallow: /connect\nDisallow: /r/\n\nSitemap: {config.BASE_URL}/sitemap.xml\n")


@raw.get("/sitemap.xml")
def sitemap():
    urls = "".join(f"  <url><loc>{config.BASE_URL}{p}</loc></url>\n"
                   for p in ["/", "/try", "/pricing", "/how-it-works", "/faq", "/enquire", "/privacy", "/terms"])
    return Response('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    + urls + "</urlset>\n", media_type="application/xml")
