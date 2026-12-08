"""Accesso al database dalle componenti dell'Authenticator."""

import logging
from contextlib import contextmanager

from ..database import Database
from .exceptions import StorageError

logger = logging.getLogger(__name__)


@contextmanager
def database():
    # traduciamo gli errori sqlite in un errore applicativo, anche durante il commit.
    try:
        with Database() as db:
            yield db
    except (Database.Error, OSError) as exc:
        logger.exception("Authenticator storage error")
        raise StorageError("storage_error", "The account data could not be accessed") from exc
