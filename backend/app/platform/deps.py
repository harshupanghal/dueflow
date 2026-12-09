"""Accessors for the services kept on ``app.state`` (database, clock, settings, mail, store, extractor)."""

from __future__ import annotations

from fastapi import Request

from app.delivery.mail import MailProvider
from app.platform.context import Clock
from app.platform.db import Database
from app.settings import Settings


def get_db(request: Request) -> Database:
    db: Database = request.app.state.db
    return db


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_mail(request: Request) -> MailProvider:
    mail: MailProvider = request.app.state.mail
    return mail
