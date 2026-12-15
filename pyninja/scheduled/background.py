import asyncio
import logging
from datetime import datetime
from typing import Callable, List, Tuple

from pyninja.modules import models
from pyninja.scheduled import certs, disks

LOGGER = logging.getLogger("uvicorn.default")


def bg_task_callback(task: asyncio.Task) -> None:
    """Callback for background tasks.

    Args:
        task: Takes the async task object as a parameter.
    """
    name = task.get_name()
    try:
        result = task.result()
        LOGGER.info("Background task [%s] completed successfully", name)
        LOGGER.info(result)
    except (asyncio.CancelledError, KeyboardInterrupt):
        LOGGER.debug("Terminated due to event cancellation.")
    except Exception as error:
        LOGGER.exception(error)
        LOGGER.error("Background task [%s] failed to finish", name)


async def scheduler() -> None:
    """Runs scheduler every day at a specified time."""
    scheduled: List[Tuple[str, Callable]] = []
    if models.env.cert_scan:
        scheduled.append((models.env.cert_scan.schedule, certs.monitor_cert_expiry))
    if models.env.disk_health_schedule:
        scheduled.append((models.env.disk_health_schedule, disks.monitor_disk_health))
    if not scheduled:
        LOGGER.info("No scheduled tasks to run")
        return
    LOGGER.info("Starting scheduler")
    last_check = datetime.now().replace(second=0, microsecond=0)
    interval = 10
    while True:
        await asyncio.sleep(interval)
        now = datetime.now().replace(second=0, microsecond=0)
        if now == last_check:
            continue
        last_check = now
        for schedule, func in scheduled:
            hour, minute = map(int, schedule.split(":"))
            if now.hour == hour and now.minute == minute:
                LOGGER.info("Running scheduled task %s at %s", func.__name__, now)
                task = asyncio.create_task(func(), name=func.__name__)
                task.add_done_callback(bg_task_callback)
