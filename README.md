Inspired by [countmeinbot](https://github.com/whipermr5/countmeinbot).

This is a bot to poll for attendance for weekly events, intended for separate Telegram groups of regular and casual members. It has polling features and attendance taking features.

It's still in development.

Live demo [here](https://telegram.me/nuspicklebot).

### Hosting
This project is made to be deployed with Vercel. Requires MongoDB and Redis. Instructions to be added.

### Weekly NUS Pickleball automation

The bot now has scheduled routes for the recurring Monday/Wednesday sessions:

- Friday 9:00am SGT: `/automation/friday_confirm` creates or finds that week's poll group and sends the admin a template confirmation.
- Friday 12:00pm SGT: `/automation/friday_publish` publishes only if the admin approved the 9am message.
- Monday and Wednesday 9:00am SGT: `/automation/session_confirm` counts regulars, caps non-regulars at `SESSION_CAPACITY - regulars`, and asks the admin to confirm before sending the public list and EXCO attendance buttons.

Vercel cron schedules are stored in `vercel.json` in UTC. Leave `AUTOMATION_SECRET` blank when using Vercel Cron directly, or set it and call the automation routes with the `X-Automation-Secret` header from another scheduler.

Required deployment settings for automation:

```bash
NON_REGULAR_CHAT_ID=
NON_REGULAR_THREAD_ID=
REGULAR_CHAT_ID=
REGULAR_THREAD_ID=
ATTENDANCE_CHAT_ID=
ATTENDANCE_THREAD_ID=
SESSION_CAPACITY=30
SESSION_VENUE=USC Multipurpose Courts 14 & 15
SESSION_START_TIME=19:00
SESSION_END_TIME=21:00
TIMEZONE=Asia/Singapore
```

Telegram invite links are not chat IDs. Add the bot to each target chat, then use Telegram's forwarded-message or `getUpdates` flow to discover the numeric chat IDs and forum topic/thread IDs.


### Running locally

1. Install ngrok  
   Download from: https://ngrok.com/download

2. Install dependencies  
   ```bash
   pip install -e .
    ```

3. Create a tunnel to localhost port (5000 by default)

   ```bash
   ngrok http 5000
   ```

4. Set the Telegram webhook

   ```bash
   python set_webhook.py
   ```

5. Run the app

   ```bash
   flask --app src.api.app run --reload
   ```

