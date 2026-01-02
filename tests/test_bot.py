"""
Test script to verify Telegram bot connectivity
"""

import asyncio
from telegram import Bot
from app.config import settings


async def test_bot():
    """Test bot connection and webhook status"""
    bot = Bot(token=settings.TELEGRAM_TOKEN)

    try:
        # Get bot info
        me = await bot.get_me()
        print(f"✅ Bot connected: @{me.username}")
        print(f"   Bot ID: {me.id}")
        print(f"   Name: {me.first_name}")

        # Check webhook
        webhook_info = await bot.get_webhook_info()
        print(f"\n📡 Webhook Status:")
        print(f"   URL: {webhook_info.url}")
        print(f"   Has Custom Certificate: {webhook_info.has_custom_certificate}")
        print(f"   Pending Updates: {webhook_info.pending_update_count}")
        if webhook_info.last_error_message:
            print(f"   ⚠️  Last Error: {webhook_info.last_error_message}")
            print(f"   Error Date: {webhook_info.last_error_date}")

        if not webhook_info.url:
            print(f"\n⚠️  No webhook set! Bot is not configured for webhooks.")
            print(
                f"   Expected webhook: {settings.WEBHOOK_URL}{settings.TELEGRAM_WEBHOOK_PATH}"
            )
        elif (
            webhook_info.url
            != f"{settings.WEBHOOK_URL}{settings.TELEGRAM_WEBHOOK_PATH}"
        ):
            print(f"\n⚠️  Webhook mismatch!")
            print(f"   Current: {webhook_info.url}")
            print(
                f"   Expected: {settings.WEBHOOK_URL}{settings.TELEGRAM_WEBHOOK_PATH}"
            )
        else:
            print(f"\n✅ Webhook configured correctly!")
            print(f"\n💡 Bot is ready! Send /start to @{me.username} on Telegram")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        await bot.close()


if __name__ == "__main__":
    print("🤖 Testing Telegram Bot Configuration\n")
    asyncio.run(test_bot())
