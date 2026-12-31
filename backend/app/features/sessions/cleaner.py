import asyncio
import logging

from app.core.config import get_settings
from app.core.database import get_database
from app.features.sessions.repository import SessionsRepository
from app.features.sessions.service import SessionsService

logger = logging.getLogger(__name__)


async def run_expired_sessions_cleaner() -> None:
    settings = get_settings()
    interval_seconds = settings.session_cleanup_interval_minutes * 60
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            db = get_database()
            repo = SessionsRepository(db)
            service = SessionsService(repo)
            purged = await service.sweep_expired_sessions()
            if purged > 0:
                logger.info("Purged %d expired sessions and their data", purged)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning("Error during expired session sweep: %s", e)
