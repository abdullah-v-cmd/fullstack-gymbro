import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .models import BlogPost, Message, Plan, User
from .services import auth_service

logger = logging.getLogger("musclebros.seed")

# Curated Unsplash images — gym / equipment / supplements / male athletes only
IMG = {
    "blog1": "https://images.unsplash.com/photo-1534438327276-14e5300c3a48?auto=format&fit=crop&w=1200&q=70",
    "blog2": "https://images.unsplash.com/photo-1517836357463-d25dfeac3438?auto=format&fit=crop&w=1200&q=70",
    "blog3": "https://images.unsplash.com/photo-1571019613454-1cb2f99b2d8b?auto=format&fit=crop&w=1200&q=70",
    "blog4": "https://images.unsplash.com/photo-1581009146145-b5ef050c2e1e?auto=format&fit=crop&w=1200&q=70",
}


async def seed_admin(db: AsyncSession) -> None:
    existing = await db.scalar(
        select(User).where(User.email == settings.SEED_ADMIN_EMAIL.lower())
    )
    if existing:
        # Make sure the seed account is an admin
        if existing.role != "admin":
            existing.role = "admin"
            await db.commit()
        return
    admin = User(
        email=settings.SEED_ADMIN_EMAIL.lower(),
        name=settings.SEED_ADMIN_NAME,
        password_hash=auth_service.hash_password(settings.SEED_ADMIN_PASSWORD),
        role="admin",
        must_change_password=False,
    )
    db.add(admin)
    await db.commit()
    logger.info("Seeded admin user: %s", settings.SEED_ADMIN_EMAIL)


async def seed_plans(db: AsyncSession) -> None:
    count = await db.scalar(select(func.count(Plan.id)))
    if count:
        return
    plans = [
        Plan(
            name="Bronze",
            description="Get started. Full access to our partnered gym network across the UK.",
            price_gbp=9.99,
            duration_days=30,
            features=["Gym access at partnered gyms", "Training app & routines", "Community access"],
        ),
        Plan(
            name="Silver",
            description="Train and fuel. Everything in Bronze plus free supplement support.",
            price_gbp=19.99,
            duration_days=30,
            features=[
                "Everything in Bronze",
                "Free supplements (protein & vitamins)",
                "Monthly nutrition guidance",
            ],
        ),
        Plan(
            name="Gold",
            description="The full journey. Training, fuel, and a dedicated mentor in your corner.",
            price_gbp=34.99,
            duration_days=30,
            features=[
                "Everything in Silver",
                "1:1 mentorship (6-12 months)",
                "Priority support",
                "Goal-setting & accountability check-ins",
            ],
        ),
    ]
    db.add_all(plans)
    await db.commit()
    logger.info("Seeded %d plans", len(plans))


async def seed_messages(db: AsyncSession) -> None:
    count = await db.scalar(select(func.count(Message.id)))
    if count:
        return
    msgs = [
        Message(name="Jordan Hayes", email="jordan.h@example.com",
                message="How do I apply for the free mentorship programme? I'm 17 and based in Manchester."),
        Message(name="Marcus Bell", email="marcus.b@example.com",
                message="Do you have partnered gyms in Birmingham? I'd like to join."),
        Message(name="Anonymous Visitor", email="visitor@example.com",
                message="I want to speak to a human about volunteering.", is_from_chatbot=True),
        Message(name="Tyler Quinn", email="tyler.q@example.com",
                message="Are the supplements really free with the Silver plan?"),
        Message(name="Coach Daniel", email="daniel.coach@example.com",
                message="I run a gym in Leeds and would love to partner with Muscle Bros."),
    ]
    db.add_all(msgs)
    await db.commit()
    logger.info("Seeded %d messages", len(msgs))


async def seed_blog(db: AsyncSession) -> None:
    count = await db.scalar(select(func.count(BlogPost.id)))
    if count:
        return
    posts = [
        BlogPost(
            title="Why We Train: Discipline Over Motivation",
            slug="why-we-train-discipline-over-motivation",
            excerpt="Motivation fades. Discipline is what shows up on the cold mornings. Here's how the iron teaches it.",
            cover_image=IMG["blog1"],
            author="Coach Daniel",
            tags=["mindset", "training"],
            content=(
                "Motivation is a feeling. Discipline is a decision.\n\n"
                "At Muscle Bros we don't sell motivation — we build discipline. The barbell "
                "doesn't care how you feel. It only responds to consistent, honest effort. "
                "That lesson carries straight off the gym floor and into the rest of life: "
                "school, work, relationships, the streets.\n\n"
                "Every young man who walks through our doors learns the same first rule — "
                "show up. Show up when it's raining. Show up when you're tired. Show up when "
                "no one is watching. The reps you put in alone are the ones that change you.\n\n"
                "Start with one session this week. Then two. The habit is the win."
            ),
        ),
        BlogPost(
            title="From the Streets to the Squat Rack: Jordan's Story",
            slug="from-the-streets-to-the-squat-rack-jordans-story",
            excerpt="At 16 he was heading down the wrong path. A mentor and a membership changed the trajectory.",
            cover_image=IMG["blog2"],
            author="Muscle Bros Team",
            tags=["impact", "stories"],
            content=(
                "Jordan came to us angry and with nowhere to put it.\n\n"
                "Eighteen months on, he's mentoring younger lads himself. The gym gave him "
                "a place to belong, his mentor gave him someone to answer to, and the routine "
                "gave him structure he'd never had.\n\n"
                "\"I used to think strength was about who you could scare,\" he says. "
                "\"Now I know it's about who you can lift up.\"\n\n"
                "This is what your membership funds — real second chances for real young men."
            ),
        ),
        BlogPost(
            title="Supplements 101: What We Provide and Why",
            slug="supplements-101-what-we-provide-and-why",
            excerpt="Protein, creatine, vitamins — a no-nonsense guide to the basics we cover for members.",
            cover_image=IMG["blog3"],
            author="Coach Daniel",
            tags=["nutrition", "supplements"],
            content=(
                "Supplements aren't magic — food comes first. But the right basics make a real "
                "difference, and for many of our members cost is a barrier. So we remove it.\n\n"
                "What we cover on Silver and Gold plans:\n"
                "- Whey or plant protein to hit daily targets\n"
                "- A basic multivitamin for the gaps\n"
                "- Creatine monohydrate — the most studied supplement there is\n\n"
                "We teach members how and when to use them, so the habit outlasts the handout."
            ),
        ),
        BlogPost(
            title="What a Mentor Actually Does",
            slug="what-a-mentor-actually-does",
            excerpt="Mentorship isn't lectures. It's showing up, asking hard questions, and holding the line.",
            cover_image=IMG["blog4"],
            author="Muscle Bros Team",
            tags=["mentorship"],
            content=(
                "A mentor is not a teacher and not a parent. A mentor is the older brother who's "
                "already walked the road.\n\n"
                "Over 6 to 12 months, each young man is paired with someone who checks in weekly, "
                "sets goals with him, trains alongside him, and — crucially — calls him out when "
                "he slips. Accountability is love.\n\n"
                "Want to mentor? Head to Get Involved and apply. We'll train you up."
            ),
        ),
    ]
    db.add_all(posts)
    await db.commit()
    logger.info("Seeded %d blog posts", len(posts))


async def run_seed(db: AsyncSession) -> None:
    await seed_admin(db)
    await seed_plans(db)
    await seed_messages(db)
    await seed_blog(db)
