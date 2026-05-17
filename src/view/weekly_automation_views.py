"""Views for scheduled weekly pickleball automation."""

from telegram import InlineKeyboardButton

from src.model import AttendanceList, EventPoll, PollGroup
from src.util import (
    Membership,
    encode_weekly_automation,
    escape_markdown_characters,
)
from src.view.poll_views import generate_poll_details_template, generate_poll_group_text


def build_friday_confirmation_text(
    poll_group: PollGroup, polls: list[EventPoll]
) -> str:
    """Builds the Friday 9am template confirmation message."""
    return "\n".join(
        [
            "*Weekly poll draft ready*",
            "",
            generate_poll_group_text(poll_group, polls, Membership.NON_REGULAR),
            escape_markdown_characters("-------------------------"),
            generate_poll_group_text(poll_group, polls, Membership.REGULAR),
            "",
            escape_markdown_characters(
                "Both signup views point to the same two event records."
            ),
            escape_markdown_characters(
                "Approve now to publish at noon, or publish immediately."
            ),
        ]
    )


def build_friday_confirmation_buttons(poll_group_id: str):
    """Builds admin buttons for the Friday poll confirmation."""
    return [
        [
            InlineKeyboardButton(
                "Approve both for 12pm",
                callback_data=encode_weekly_automation(
                    "approve_both", poll_group_id
                ),
            )
        ],
        [
            InlineKeyboardButton(
                "Approve regulars only",
                callback_data=encode_weekly_automation(
                    "approve_regulars", poll_group_id
                ),
            )
        ],
        [
            InlineKeyboardButton(
                "Publish both now",
                callback_data=encode_weekly_automation("publish_both", poll_group_id),
            )
        ],
    ]


def build_day_of_confirmation_text(poll: EventPoll, total_capacity: int) -> str:
    """Builds the day-of attendance confirmation text."""
    regular_count = len(poll.regulars)
    available_slots = max(total_capacity - regular_count, 0)
    confirmed_non_regulars = poll.non_regulars[:available_slots]
    waitlisted_non_regulars = poll.non_regulars[available_slots:]
    body = ["*Session confirmation*", ""]
    body.extend(generate_poll_details_template(poll, markdown_v2=True))
    body.extend(
        [
            "",
            escape_markdown_characters(f"Capacity: {total_capacity}"),
            escape_markdown_characters(f"Regular signups: {regular_count}"),
            escape_markdown_characters(
                f"Confirmed non-regular slots: {available_slots}"
            ),
            "",
            "*Confirmed non\\-regulars*",
        ]
    )
    if confirmed_non_regulars:
        for index, person in enumerate(confirmed_non_regulars, 1):
            body.append(f"{index}\\. {escape_markdown_characters(person)}")
    else:
        body.append(escape_markdown_characters("None"))

    if waitlisted_non_regulars:
        body.extend(["", "*Waitlist*"])
        for index, person in enumerate(waitlisted_non_regulars, 1):
            body.append(f"{index}\\. {escape_markdown_characters(person)}")

    body.extend(
        [
            "",
            escape_markdown_characters(
                "Confirm to send the list to signups and attendance buttons to EXCO."
            ),
        ]
    )
    return "\n".join(body)


def build_day_of_confirmation_buttons(poll: EventPoll):
    """Builds admin buttons for day-of confirmation."""
    return [
        [
            InlineKeyboardButton(
                "Confirm and send",
                callback_data=encode_weekly_automation("confirm_session", poll.id),
            )
        ]
    ]


def build_confirmed_list_text(
    attendance_list: AttendanceList, total_capacity: int
) -> str:
    """Builds the public confirmed attendance list."""
    body = ["*Confirmed attendance*", ""]
    for line in attendance_list.details:
        body.append(escape_markdown_characters(line))
    body.extend(
        [
            "",
            escape_markdown_characters(f"Total capacity: {total_capacity}"),
            "",
            "*Non\\-Regulars*",
        ]
    )
    if attendance_list.non_regulars:
        for index, person in enumerate(attendance_list.non_regulars, 1):
            body.append(f"{index}\\. {escape_markdown_characters(person.name)}")
    else:
        body.append(escape_markdown_characters("None"))

    body.extend(["", "*Regulars*"])
    if attendance_list.regulars:
        for index, person in enumerate(attendance_list.regulars, 1):
            body.append(f"{index}\\. {escape_markdown_characters(person.name)}")
    else:
        body.append(escape_markdown_characters("None"))

    return "\n".join(body)
