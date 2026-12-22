"""Deterministic mock data. Every name, email and number here is made up."""
import random
import secrets
from datetime import date, datetime, timedelta

from .auth import hash_pw
from .db import PUBLIC_BASE, TRUST_NAME
from .models import Fund, Invite, Outbox, ProgressEntry, Report, Scholar, Term, User

FUNDS = [
    ("Rahat Ara Memorial Fund", "Qureshi", "whatsapp", 2015,
     "Set up in memory of a much-loved grandmother who taught girls to read in her own courtyard. It covers fees, books and uniforms.",
     "Grades 4 to 8. Family income under Rs 60,000 a month. Attendance above 80% to renew each year."),
    ("Mian Nazir Ahmed Scholarship", "Nazir", "email", 2011,
     "A family gift that has kept bright boys and girls in school through the middle years, when many have to leave to work.",
     "Grades 6 to 10. Recommended by a class teacher. Renewed each year on steady effort, not only marks."),
    ("Bilqees Bano Girls' Education Fund", "Siddiqui", "whatsapp", 2018,
     "For girls who would otherwise stop after primary school. The fund pays fees and a monthly travel allowance.",
     "Girls in Grades 5 to 10. First in the family to reach secondary school, where possible."),
    ("Anwar Science Fund", "Malik", "email", 2020,
     "Started by a retired chemistry teacher's children to give curious students lab kits, books and fees.",
     "Grades 7 to 10. A real interest in science, shown through class work or a teacher's word."),
]

# (first, last, grade); 6/6/5/5 across the four funds.
SCHOLARS = [
    ("Ayesha", "Khan", 7), ("Bilal", "Ahmed", 5), ("Zainab", "Habib", 8), ("Hamza", "Iqbal", 4), ("Mahnoor", "Shah", 6), ("Saad", "Butt", 7),
    ("Fatima", "Noor", 9), ("Ali", "Hassan", 6), ("Iqra", "Yousaf", 10), ("Umar", "Farooq", 8), ("Hira", "Aslam", 7), ("Danish", "Mirza", 9),
    ("Maryam", "Tahir", 5), ("Sana", "Riaz", 8), ("Areeba", "Javed", 6), ("Kinza", "Latif", 10), ("Rimsha", "Ashraf", 9),
    ("Hassan", "Rehman", 10), ("Laiba", "Anwar", 7), ("Ahmed", "Saleem", 9), ("Noor", "Fatima", 8), ("Taha", "Qadir", 8),
]
FUND_OF = [0] * 6 + [1] * 6 + [2] * 5 + [3] * 5
NO_PUBLIC = {4, 11, 16}
NO_REPORT = {4, 16}
PENDING_NOW = {0, 3, 6, 9, 1, 8, 13, 17, 20}  # 0, 3, 6, 9 belong to teacher@demo.pk

ACHIEVEMENTS = [
    "Read three Urdu storybooks independently and told the class about them.",
    "Came first in the class spelling bee.",
    "Helped younger pupils with their times tables after school.",
    "Scored full marks in the mid-term maths test.",
    "Took part in the inter-school science fair with a water filter model.",
    "Recited a Faiz poem at the annual function.",
    "Joined the school cricket team and has not missed a practice.",
    "Wrote a short essay on Lahore's old gates that was put up on the notice board.",
    "Improved English reading by two levels this term.",
    "Was chosen as class monitor for the term.",
    "Finished the term's library challenge with twelve books read.",
    "Built a small circuit that lights an LED in the science lab.",
    "Won second prize in the drawing competition.",
    "Kept a neat and complete notebook in every subject.",
    "Helped organise the school's tree planting day.",
    "Got an A in the computer studies practical.",
    "Gave the morning assembly talk on keeping the school clean.",
    "Moved up from the C group to the B group in mathematics.",
]
NOTES = [
    "Missed a week in October because of a family wedding, and caught up well.",
    "Needs a little more practice with written English.",
    "Very confident in class discussions now.",
    "Travel to school has been hard during the smog weeks.",
    "A parent came to the parent-teacher meeting and was very pleased.",
    "",
]


def seed(db):
    rng = random.Random(7)
    pw = hash_pw("demo1234")  # one hash shared by all demo accounts keeps start-up fast

    terms = [Term(name="Autumn 2025", start_date=date(2025, 8, 18), end_date=date(2025, 12, 19)),
             Term(name="Spring 2026", start_date=date(2026, 1, 5), end_date=date(2026, 5, 29)),
             Term(name="Autumn 2026", start_date=date(2026, 8, 17), end_date=date(2026, 12, 18), is_current=True)]
    funds = [Fund(name=n, family_name=fam, preferred_channel=ch, established_year=yr, description=desc, criteria=crit,
                  contact_email=f"family{i + 1}@demo.pk", contact_phone=f"0300-00001{i + 1:02d}")
             for i, (n, fam, ch, yr, desc, crit) in enumerate(FUNDS)]
    db.add_all(terms + funds)
    db.flush()

    phone = iter(f"0300-{n:07d}" for n in range(1, 100))
    admin = User(email="admin@demo.pk", name="Saima Rauf", role="admin", phone=next(phone), password_hash=pw)
    teachers = [User(email=e, name=n, role="teacher", phone=next(phone), password_hash=pw) for e, n in
                [("teacher@demo.pk", "Farah Naveed"), ("teacher2@demo.pk", "Usman Tariq"), ("teacher3@demo.pk", "Hina Javed")]]
    sponsors = [User(email="sponsor@demo.pk" if i == 0 else f"sponsor{i + 1}@demo.pk", name=f"{f.family_name} family",
                     role="sponsor", fund_id=f.id, phone=next(phone), password_hash=pw) for i, f in enumerate(funds)]
    db.add_all([admin, *teachers, *sponsors])
    db.flush()

    scholars = []
    for i, (first, last, grade) in enumerate(SCHOLARS):
        scholars.append(Scholar(fund_id=funds[FUND_OF[i]].id, teacher_id=teachers[i % 3].id, first_name=first,
                                last_name=last, class_name=f"Grade {grade}", joined_year=rng.choice([2023, 2024, 2025]),
                                consent_report=i not in NO_REPORT, consent_public=i not in NO_PUBLIC,
                                consent_photo=i % 2 == 0))
    db.add_all(scholars)
    db.flush()

    for ti, term in enumerate(terms):
        for i, s in enumerate(scholars):
            if ti == 2 and i in PENDING_NOW:
                continue
            att = max(62, min(100, 82 + (i * 7) % 16 + ti * 2 + rng.randint(-6, 5)))
            band = "A" if att >= 95 else "B" if att >= 88 else "C" if att >= 80 else rng.choice("CD")
            day = term.end_date - timedelta(days=rng.randint(3, 20)) if ti < 2 else date(2026, 12, rng.randint(1, 15))
            db.add(ProgressEntry(scholar_id=s.id, term_id=term.id, teacher_id=s.teacher_id, attendance_pct=att,
                                 grade_band=band, achievement=rng.choice(ACHIEVEMENTS), note=rng.choice(NOTES),
                                 updated_at=datetime.combine(day, datetime.min.time()) + timedelta(hours=rng.randint(8, 15))))

    for term in terms[:2]:
        for f in funds:
            sent = datetime.combine(term.end_date, datetime.min.time()) + timedelta(days=4, hours=11)
            rep = Report(fund_id=f.id, term_id=term.id, token=secrets.token_urlsafe(16),
                         generated_at=sent - timedelta(hours=2), generated_by=admin.id)
            db.add(rep)
            db.flush()
            to = f.contact_email if f.preferred_channel == "email" else f.contact_phone
            db.add(Outbox(report_id=rep.id, channel=f.preferred_channel, recipient=to, sent_at=sent, sent_by=admin.id,
                          message=f"Assalam o Alaikum {f.family_name} family, the {term.name} report for the {f.name} "
                                  f"is ready: {PUBLIC_BASE}/r/{rep.token}. With thanks, {TRUST_NAME}."))

    db.add_all([Invite(code="TEACH-2027", role="teacher", created_by=admin.id),
                Invite(code="FAMILY-2027", role="sponsor", fund_id=funds[0].id, created_by=admin.id)])
    db.commit()
