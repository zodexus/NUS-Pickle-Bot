"""Handlers for scheduled weekly automation callbacks."""

from telegram import Update
from telegram.ext import ConversationHandler

from src.service.weekly_automation_service import WeeklyAutomationService
from src.util import CustomContext, decode_weekly_automation


class WeeklyAutomationHandler:
    """Callback handlers for admin approval buttons."""

    def __init__(self, weekly_automation_service: WeeklyAutomationService, redis_client):
        self.weekly_automation_service = weekly_automation_service
        self.redis_client = redis_client

    async def handle_callback(self, update: Update, _: CustomContext) -> int:
        """Handles weekly automation admin callbacks."""
        action, object_id = decode_weekly_automation(update.callback_query.data)
        await update.callback_query.answer()

        if action in ("approve_both", "approve_regulars") and object_id:
            mode = "both" if action == "approve_both" else "regulars"
            self.redis_client.set(
                f"weekly_publish_approved:{object_id}", mode, ex=86400
            )
            await update.callback_query.edit_message_reply_markup(reply_markup=None)
            await update.callback_query.message.reply_text(
                f"Approved. The 12pm scheduled publish will send {mode}."
            )
            return ConversationHandler.END

        if action == "publish_both" and object_id:
            await update.callback_query.edit_message_reply_markup(reply_markup=None)
            await self.weekly_automation_service.publish_weekly_polls(
                object_id, include_non_regulars=True
            )
            return ConversationHandler.END

        if action == "confirm_session" and object_id:
            await update.callback_query.edit_message_reply_markup(reply_markup=None)
            await self.weekly_automation_service.confirm_session(object_id)
            return ConversationHandler.END

        await update.callback_query.message.reply_text(
            "I could not understand that automation action."
        )
        return ConversationHandler.END
