from pathlib import Path
from uuid import UUID

import edge_tts
from sqlalchemy import select
from taskiq_redis import RedisStreamBroker

from app.config import settings

broker = RedisStreamBroker(url=settings.redis_url)


@broker.task
async def generate_word_audio(lexeme_id: str) -> str:
    """Generate French TTS audio and persist it under the shared /data volume."""
    from app.database import SessionLocal
    from app.models import Lexeme

    async with SessionLocal() as session:
        lexeme = await session.scalar(select(Lexeme).where(Lexeme.id == UUID(lexeme_id)))
        if lexeme is None:
            return "lexeme-not-found"
        if lexeme.audio_path:
            return lexeme.audio_path

        audio_dir = Path(settings.data_dir) / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        destination = audio_dir / f"{lexeme.id}.mp3"
        communicate = edge_tts.Communicate(lexeme.lemma, settings.tts_voice)
        await communicate.save(str(destination))

        lexeme.audio_path = f"/media/audio/{destination.name}"
        await session.commit()
        return lexeme.audio_path
