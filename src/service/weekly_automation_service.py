"""Scheduled workflows for NUS Pickleball weekly sessions."""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from telegram import Bot, InlineKeyboardMarkup
from telegram.constants import ParseMode

from src.model import AttendanceList, EventPoll, PollGroup
from src.util import Membership
from src.view import (
    build_refresh_summary_button,
    build_take_attendance_buttons,
    build_take_attendance_text,
    build_voting_buttons,
    generate_poll_group_text,
)

from .attendance_service import AttendanceService
from .poll_group_service import PollGroupService
from .poll_service import PollService


@dataclass(frozen=True)
class WeeklyAutomationConfig:
    """Runtime settings for the weekly pickleball workflow."""

    admin_chat_id: int
    non_regular_chat_id: int | None
    regular_chat_id: int | None
    attendance_chat_id: int | None
    non_regular_thread_id: int | None = None
    regular_thread_id: int | None = None
    attendance_thread_id: int | None = None
    timezone: str = "Asia/Singapore"
    total_capacity: int = 30
    venue: str = "USC Multipurpose Courts 14 & 15"
    start_time: time = time(19, 0)
    end_time: time = time(21, 0)


class WeeklyAutomationService:
    """Creates, confirms, publishes and imports weekly pickleball sessions."""

    def __init__(
        self,
        config: WeeklyAutomationConfig,
        poll_service: PollService,
        poll_group_service: PollGroupService,
        attendance_service: AttendanceService,
        bot: Bot,
    ):
        self.config = config
        self.poll_service = poll_service
        self.poll_group_service = poll_group_service
        self.attendance_service = attendance_service
        self.bot = bot

    def get_this_week_session_dates(self, now: datetime | None = None):
        """Returns the Monday and Wednesday session dates for the current week."""
        now = now or datetime.now(ZoneInfo(self.config.timezone))
        monday = now.date() - timedelta(days=now.weekday())
        return monday, monday + timedelta(days=2)

    def build_weekly_title(self, now: datetime | None = None) -> str:
        """Builds titles like PB May Week 3."""
        monday, _ = self.get_this_week_session_dates(now)
        week_number = ((monday.day - 1) // 7) + 1
        return f"PB {monday.strftime('%b')} Week {week_number}"

    def build_weekly_poll_data(self, now: datetime | None = None) -> list[list[str]]:
        """Builds poll data in the format expected by PollService."""
        monday, wednesday = self.get_this_week_session_dates(now)
        rows = []
        for session_date in (monday, wednesday):
            start_dt = datetime.combine(session_date, self.config.start_time)
            end_dt = datetime.combine(session_date, self.config.end_time)
            rows.append([start_dt.isoformat(), end_dt.isoformat(), self.config.venue])
        return rows

    def get_or_create_weekly_poll_group(
        self, owner_id: int, now: datetime | None = None
    ) -> tuple[PollGroup, list[EventPoll]]:
        """Finds or creates this week's two-session poll group."""
        title = self.build_weekly_title(now)
        poll_group = self.poll_group_service.get_poll_group_by_owner_and_name(
            owner_id, title
        )
        if poll_group is None:
            poll_ids = self.poll_service.save_event_polls(
                self.build_weekly_poll_data(now)
            )
            poll_group = self.poll_group_service.create_poll_group(
                owner_id, title, poll_ids
            )
            self.poll_service.update_poll_group_id(poll_ids, poll_group.id)
        return self.poll_group_service.get_full_poll_group_details(poll_group.id)

    async def send_friday_template_confirmation(
        self, owner_id: int, now: datetime | None = None
    ) -> None:
        """Sends the admin a Friday 9am confirmation with the generated template."""
        poll_group, polls = self.get_or_create_weekly_poll_group(owner_id, now)
        from src.view.weekly_automation_views import (
            build_friday_confirmation_buttons,
            build_friday_confirmation_text,
        )

        await self.bot.send_message(
            chat_id=self.config.admin_chat_id,
            text=build_friday_confirmation_text(poll_group, polls),
            reply_markup=InlineKeyboardMarkup(
                build_friday_confirmation_buttons(poll_group.id)
            ),
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    async def publish_weekly_polls(
        self, poll_group_id: str, include_non_regulars: bool = True
    ) -> None:
        """Publishes regular and non-regular signup views to configured chats."""
        poll_group, polls = self.poll_group_service.get_full_poll_group_details(
            poll_group_id
        )
        if include_non_regulars:
            await self._send_poll_view(
                poll_group,
                polls,
                Membership.NON_REGULAR,
                self.config.non_regular_chat_id,
            )
        await self._send_poll_view(
            poll_group, polls, Membership.REGULAR, self.config.regular_chat_id
        )
        mode = "both signup chats" if include_non_regulars else "the regulars chat"
        await self.bot.send_message(
            chat_id=self.config.admin_chat_id,
            text=f"Published {poll_group.name} to {mode}.",
        )

    async def _send_poll_view(
        self,
        poll_group: PollGroup,
        polls: list[EventPoll],
        membership: Membership,
        chat_id: int | None,
    ) -> None:
        if chat_id is None:
            return
        thread_id = (
            self.config.regular_thread_id
            if membership == Membership.REGULAR
            else self.config.non_regular_thread_id
        )
        kwargs = {"message_thread_id": thread_id} if thread_id else {}
        await self.bot.send_message(
            chat_id=chat_id,
            text=generate_poll_group_text(poll_group, polls, membership),
            reply_markup=InlineKeyboardMarkup(
                build_voting_buttons(polls, membership, str(poll_group.owner_id))
            ),
            parse_mode=ParseMode.MARKDOWN_V2,
            **kwargs,
        )

    async def send_day_of_confirmation(self, poll_id: str) -> None:
        """Sends admin a confirmation for non-regular capacity and attendance export."""
        poll = self.poll_service.get_event_poll(poll_id)
        from src.view.weekly_automation_views import (
            build_day_of_confirmation_buttons,
            build_day_of_confirmation_text,
        )

        await self.bot.send_message(
            chat_id=self.config.admin_chat_id,
            text=build_day_of_confirmation_text(poll, self.config.total_capacity),
            reply_markup=InlineKeyboardMarkup(build_day_of_confirmation_buttons(poll)),
            parse_mode=ParseMode.MARKDOWN_V2,
        )

    async def send_next_session_confirmation(
        self, owner_id: int, now: datetime | None = None
    ) -> None:
        """Finds today's session and sends the day-of admin confirmation."""
        _, polls = self.get_or_create_weekly_poll_group(owner_id, now)
        today = (now or datetime.now(ZoneInfo(self.config.timezone))).date()
        for poll in polls:
            if datetime.fromisoformat(poll.start_time).date() == today:
                await self.send_day_of_confirmation(poll.id)
                return
        await self.bot.send_message(
            chat_id=self.config.admin_chat_id,
            text="No pickleball session was found for today.",
        )

    def build_confirmed_attendance_list(self, poll: EventPoll) -> AttendanceList:
        """Builds the capped attendance list from regular count and signup order."""
        available_slots = max(self.config.total_capacity - len(poll.regulars), 0)
        confirmed_poll = EventPoll(
            poll.start_time,
            poll.end_time,
            poll.details,
            poll.allocations,
            is_active=poll.is_active,
        )
        confirmed_poll.id = poll.id
        confirmed_poll.poll_group_id = poll.poll_group_id
        confirmed_poll.regulars = poll.regulars.copy()
        confirmed_poll.non_regulars = poll.non_regulars[:available_slots]
        return AttendanceList.from_poll(confirmed_poll, str(self.config.admin_chat_id))

    async def confirm_session(self, poll_id: str) -> None:
        """Sends the confirmed list publicly and attendance buttons to EXCO."""
        poll = self.poll_service.get_event_poll(poll_id)
        attendance_list = self.build_confirmed_attendance_list(poll)
        attendance_list = self.attendance_service.create_attendance_list(
            attendance_list, str(self.config.admin_chat_id)
        )
        from src.view.weekly_automation_views import build_confirmed_list_text

        non_regular_kwargs = (
            {"message_thread_id": self.config.non_regular_thread_id}
            if self.config.non_regular_thread_id
            else {}
        )
        if self.config.non_regular_chat_id is not None:
            await self.bot.send_message(
                chat_id=self.config.non_regular_chat_id,
                text=build_confirmed_list_text(
                    attendance_list, self.config.total_capacity
                ),
                parse_mode=ParseMode.MARKDOWN_V2,
                **non_regular_kwargs,
            )

        if self.config.attendance_chat_id is not None:
            attendance_kwargs = (
                {"message_thread_id": self.config.attendance_thread_id}
                if self.config.attendance_thread_id
                else {}
            )
            await self.bot.send_message(
                chat_id=self.config.attendance_chat_id,
                text=build_confirmed_list_text(
                    attendance_list, self.config.total_capacity
                ),
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=InlineKeyboardMarkup(
                    build_refresh_summary_button(attendance_list)
                ),
                **attendance_kwargs,
            )
            await self.bot.send_message(
                chat_id=self.config.attendance_chat_id,
                text=build_take_attendance_text(),
                **attendance_kwargs,
            )
            attendance_buttons = build_take_attendance_buttons(attendance_list)
            for index, buttons in enumerate(attendance_buttons):
                await self.bot.send_message(
                    chat_id=self.config.attendance_chat_id,
                    text=f"Part {index + 1}",
                    reply_markup=InlineKeyboardMarkup(buttons),
                    **attendance_kwargs,
                )

        await self.bot.send_message(
            chat_id=self.config.admin_chat_id,
            text=f"Confirmed attendance for {poll.get_title()} and sent EXCO buttons.",
        )
