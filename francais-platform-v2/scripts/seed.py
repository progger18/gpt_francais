import asyncio

from sqlalchemy import select

from app.database import SessionLocal, engine
from app.models import GrammarExercise

EXERCISES = [
    {
        "slug": "present-etre-a1",
        "title": "Être — Présent",
        "level": "A1",
        "topic": "Présent",
        "prompt_text": "Je ___ étudiant.",
        "options": ["suis", "es", "est"],
        "accepted_answers": ["suis"],
        "explanation": "С глаголом être форма для je — suis.",
        "difficulty": 1,
    },
    {
        "slug": "present-avoir-a1",
        "title": "Avoir — Présent",
        "level": "A1",
        "topic": "Présent",
        "prompt_text": "Nous ___ un livre.",
        "options": ["avez", "avons", "ont"],
        "accepted_answers": ["avons"],
        "explanation": "С avoir форма для nous — avons.",
        "difficulty": 1,
    },
    {
        "slug": "passe-compose-a2",
        "title": "Passé composé — manger",
        "level": "A2",
        "topic": "Passé Composé",
        "prompt_text": "Hier, elle a ___. (manger)",
        "options": ["mangé", "mangeait", "mangera"],
        "accepted_answers": ["mangé"],
        "explanation": "Passé composé глагола manger: avoir + participe passé (mangé).",
        "difficulty": 2,
    },
    {
        "slug": "imparfait-b1",
        "title": "Imparfait — être",
        "level": "B1",
        "topic": "Imparfait",
        "prompt_text": "Quand j'étais petit, je ___ très timide.",
        "options": ["suis", "étais", "serai"],
        "accepted_answers": ["étais"],
        "explanation": "Для описания состояния в прошлом используется imparfait: j'étais.",
        "difficulty": 2,
    },
    {
        "slug": "futur-simple-b1",
        "title": "Futur simple — aller",
        "level": "B1",
        "topic": "Futur Simple",
        "prompt_text": "Demain, nous ___ au musée. (aller)",
        "options": ["allons", "irons", "sommes allés"],
        "accepted_answers": ["irons"],
        "explanation": "Futur simple глагола aller: j'irai, tu iras, nous irons.",
        "difficulty": 3,
    },
    {
        "slug": "subjonctif-b2",
        "title": "Subjonctif — il faut que",
        "level": "B2",
        "topic": "Subjonctif présent",
        "prompt_text": "Il faut que tu ___ à l'heure. (être)",
        "options": ["es", "sois", "seras"],
        "accepted_answers": ["sois"],
        "explanation": "После il faut que используется subjonctif: que tu sois.",
        "difficulty": 4,
    },
    {
        "slug": "subjonctif-passe-c1",
        "title": "Subjonctif passé — concession",
        "level": "C1",
        "topic": "Subjonctif passé",
        "prompt_text": "Bien qu'elle ___ déjà partie, nous avons attendu.",
        "options": ["est", "soit", "sera"],
        "accepted_answers": ["soit"],
        "explanation": "После bien que используется subjonctif. В этом контексте: qu'elle soit partie.",
        "difficulty": 5,
    },
]


async def main() -> None:
    async with SessionLocal() as session:
        for item in EXERCISES:
            existing = await session.scalar(
                select(GrammarExercise).where(GrammarExercise.slug == item["slug"])
            )
            if existing is None:
                session.add(GrammarExercise(**item, is_published=True))
        await session.commit()
    await engine.dispose()
    print(f"Seed complete: {len(EXERCISES)} sample exercises checked.")


if __name__ == "__main__":
    asyncio.run(main())
