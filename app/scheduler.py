import asyncio
import logging
from datetime import datetime, timedelta, timezone
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select, update
from app.config import get_settings
from app.database import SessionLocal
from app.linkedin import LinkedInError, publish_post
from app.models import LinkedInCredential, PublishAttempt, ScheduledPost
from app.security import decrypt_token

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler(timezone="UTC")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def process_due_posts():
    settings = get_settings()
    now = utcnow()
    with SessionLocal() as db:
        due_ids = list(db.scalars(
            select(ScheduledPost.id)
            .where(ScheduledPost.status == "scheduled")
            .where(ScheduledPost.scheduled_at <= now)
            .where((ScheduledPost.next_attempt_at.is_(None)) | (ScheduledPost.next_attempt_at <= now))
            .order_by(ScheduledPost.scheduled_at)
            .limit(20)
        ))
    for post_id in due_ids:
        with SessionLocal() as db:
            claimed = db.execute(
                update(ScheduledPost)
                .where(ScheduledPost.id == post_id, ScheduledPost.status == "scheduled")
                .values(status="processing", updated_at=now)
            )
            db.commit()
            if claimed.rowcount != 1:
                continue
            post = db.get(ScheduledPost, post_id)
            if post is None:
                continue
            attempt = PublishAttempt(post_id=post.id, attempt_number=post.attempts + 1, outcome="started")
            post.attempts += 1
            db.add(attempt)
            db.commit()
            member_sub = post.member_sub
            content = post.text
            media_urn = post.media_urn
            attempt_id = attempt.id
            credential = db.scalar(select(LinkedInCredential).where(LinkedInCredential.member_sub == member_sub))
            encrypted_token = credential.encrypted_access_token if credential else None

        try:
            if not encrypted_token:
                raise LinkedInError("No LinkedIn credential is connected for this member")
            token = decrypt_token(encrypted_token)
            result = asyncio.run(publish_post(token, member_sub, content, media_urn))
            with SessionLocal() as db:
                post = db.get(ScheduledPost, post_id)
                attempt = db.get(PublishAttempt, attempt_id)
                if post and attempt:
                    post.status = "published"
                    post.provider_post_id = result.post_id
                    post.published_at = utcnow()
                    post.last_error = None
                    attempt.outcome = "published"
                    attempt.http_status = result.status_code
                    attempt.finished_at = utcnow()
                    db.commit()
            logger.info("Post %s published successfully", post_id)
        except LinkedInError as exc:
            with SessionLocal() as db:
                post = db.get(ScheduledPost, post_id)
                attempt = db.get(PublishAttempt, attempt_id)
                if not post or not attempt:
                    continue
                if exc.retryable:
                    attempt.outcome = "retryable_failure"
                elif exc.outcome_uncertain:
                    attempt.outcome = "failed_or_uncertain"
                else:
                    attempt.outcome = "failed"

                attempt.http_status = exc.status_code
                attempt.error_message = str(exc)
                attempt.finished_at = utcnow()
                post.last_error = str(exc)

                if exc.retryable and post.attempts < settings.max_publish_attempts:
                    delay = settings.retry_base_seconds * (2 ** (post.attempts - 1))
                    post.next_attempt_at = utcnow() + timedelta(seconds=delay)
                    post.status = "scheduled"
                    logger.warning("Post %s will retry in %s seconds", post_id, delay)

                elif exc.retryable:
                    post.status = "failed"
                    logger.error("Post %s exhausted its retry budget", post_id)

                elif exc.outcome_uncertain:
                    # Do not retry automatically: the provider may have created the post.
                    post.status = "processing"
                    logger.error(
                        "Post %s needs manual reconciliation: %s",
                        post_id,
                        exc,
                    )

                else:
                    post.status = "failed"
                    logger.error(
                        "Post %s was rejected by LinkedIn: %s",
                        post_id,
                        exc,
                    )

                db.commit()
        except Exception:
            logger.exception("Unexpected scheduler failure for post %s", post_id)
            with SessionLocal() as db:
                post = db.get(ScheduledPost, post_id)
                attempt = db.get(PublishAttempt, attempt_id)
                if post and attempt:
                    post.status = "failed"
                    post.last_error = "Unexpected internal error; inspect server logs"
                    attempt.outcome = "internal_error"
                    attempt.error_message = post.last_error
                    attempt.finished_at = utcnow()
                    db.commit()


def start_scheduler():
    if scheduler.running:
        return
    scheduler.add_job(
        process_due_posts,
        "interval",
        seconds=get_settings().scheduler_poll_seconds,
        id="process-due-posts",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
