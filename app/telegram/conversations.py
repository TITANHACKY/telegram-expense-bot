"""
Telegram bot conversation handlers for multi-step interactions
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from sqlmodel import Session, select
from datetime import datetime
from decimal import Decimal
import uuid

from app.database import engine
from app.models.user import User
from app.models.friend import Friend
from app.models.split import ExpenseSplit, SplitParticipant


# Conversation states for split creation
SPLIT_AMOUNT, SPLIT_METHOD, SPLIT_FRIENDS, SPLIT_CUSTOM_AMOUNTS, SPLIT_DESCRIPTION = (
    range(5)
)


async def split_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start the split creation conversation or handle shortcut command"""

    # Check if arguments were provided (shortcut mode)
    if context.args and len(context.args) >= 3:
        # Use the shortcut command from commands.py
        from app.telegram.commands import split_command

        await split_command(update, context)
        return ConversationHandler.END

    # No arguments - start interactive conversation
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        # Store user in context
        context.user_data["db_user_id"] = str(db_user.id)
        context.user_data["split_data"] = {}

    await update.message.reply_text(
        "💰 <b>Create New Split</b>\n\n"
        "What's the total amount?\n"
        "Example: 600\n\n"
        "💡 <b>Tip:</b> You can also use shortcuts:\n"
        "• Equal: <code>/split 600 John Alice Dinner</code>\n"
        "• Custom: <code>/split 70 me:10 John:20 Alice:40 Lunch</code>\n\n"
        "Or /cancel to stop",
        parse_mode="HTML",
    )
    return SPLIT_AMOUNT


async def split_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle amount input"""
    try:
        amount = Decimal(update.message.text.strip())
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive. Try again:")
            return SPLIT_AMOUNT

        context.user_data["split_data"]["amount"] = amount

        # Ask for split method
        keyboard = [
            [
                InlineKeyboardButton(
                    "⚖️ Equal Split", callback_data="split_method_equal"
                ),
                InlineKeyboardButton(
                    "📊 Custom Amounts", callback_data="split_method_custom"
                ),
            ],
            [InlineKeyboardButton("❌ Cancel", callback_data="split_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"💰 Total: ₹{amount}\n\n" "How do you want to split this?",
            reply_markup=reply_markup,
        )
        return SPLIT_METHOD

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid amount. Please enter a number:")
        return SPLIT_AMOUNT


async def split_method(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle split method selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "split_cancel":
        await query.edit_message_text("❌ Split creation cancelled.")
        return ConversationHandler.END

    method = query.data.replace("split_method_", "")
    context.user_data["split_data"]["method"] = method

    # Get user's friends for selection
    db_user_id = uuid.UUID(context.user_data["db_user_id"])

    with Session(engine) as session:
        friends = session.exec(select(Friend).where(Friend.user_id == db_user_id)).all()

        if not friends:
            await query.edit_message_text(
                "❌ You don't have any friends added yet.\n"
                "Use /addfriend to add friends first."
            )
            return ConversationHandler.END

        # Store friends in context
        context.user_data["available_friends"] = [
            {"id": str(f.id), "name": f.friend_name} for f in friends
        ]
        context.user_data["split_data"]["selected_friends"] = []

    # Create friend selection keyboard
    keyboard = []
    for friend in friends[:10]:  # Show first 10 friends
        keyboard.append(
            [
                InlineKeyboardButton(
                    f"[ ] {friend.friend_name}",
                    callback_data=f"friend_toggle_{friend.id}",
                )
            ]
        )
    keyboard.append(
        [
            InlineKeyboardButton("✅ Done", callback_data="friend_done"),
            InlineKeyboardButton("❌ Cancel", callback_data="split_cancel"),
        ]
    )

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"💰 Total: ₹{context.user_data['split_data']['amount']}\n"
        f"🔧 Method: {method.title()}\n\n"
        "👥 Select friends to split with:\n"
        "(Click to select/deselect)",
        reply_markup=reply_markup,
    )
    return SPLIT_FRIENDS


async def split_friends(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle friend selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "split_cancel":
        await query.edit_message_text("❌ Split creation cancelled.")
        return ConversationHandler.END

    if query.data == "friend_done":
        selected = context.user_data["split_data"]["selected_friends"]

        if not selected:
            await query.answer("⚠️ Please select at least one friend!", show_alert=True)
            return SPLIT_FRIENDS

        # Proceed based on method
        method = context.user_data["split_data"]["method"]

        if method == "equal":
            # For equal split, ask for description directly
            await query.edit_message_text(
                f"💰 Total: ₹{context.user_data['split_data']['amount']}\n"
                f"👥 Friends: {', '.join([f['name'] for f in selected])}\n\n"
                "📝 What's this expense for?\n"
                "Example: Dinner at restaurant"
            )
            return SPLIT_DESCRIPTION
        else:
            # For custom split, ask for amounts
            context.user_data["split_data"]["custom_amounts"] = {}
            context.user_data["split_data"]["current_friend_index"] = 0

            await query.edit_message_text(
                f"💰 Total: ₹{context.user_data['split_data']['amount']}\n"
                f"👥 Friends: {', '.join([f['name'] for f in selected])}\n\n"
                "💵 First, what's YOUR share?\n"
                "Example: 200"
            )
            return SPLIT_CUSTOM_AMOUNTS

    # Toggle friend selection
    if query.data.startswith("friend_toggle_"):
        friend_id = query.data.replace("friend_toggle_", "")
        selected = context.user_data["split_data"]["selected_friends"]
        available = context.user_data["available_friends"]

        # Find friend
        friend = next((f for f in available if f["id"] == friend_id), None)

        if friend:
            # Toggle selection
            if any(f["id"] == friend_id for f in selected):
                selected[:] = [f for f in selected if f["id"] != friend_id]
            else:
                selected.append(friend)

        # Update keyboard
        keyboard = []
        for f in available[:10]:
            is_selected = any(sf["id"] == f["id"] for sf in selected)
            checkbox = "✅" if is_selected else "[ ]"
            keyboard.append(
                [
                    InlineKeyboardButton(
                        f"{checkbox} {f['name']}",
                        callback_data=f"friend_toggle_{f['id']}",
                    )
                ]
            )
        keyboard.append(
            [
                InlineKeyboardButton("✅ Done", callback_data="friend_done"),
                InlineKeyboardButton("❌ Cancel", callback_data="split_cancel"),
            ]
        )

        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_reply_markup(reply_markup=reply_markup)
        return SPLIT_FRIENDS


async def split_custom_amounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle custom amount input"""
    try:
        amount = Decimal(update.message.text.strip())
        if amount < 0:
            await update.message.reply_text("❌ Amount cannot be negative. Try again:")
            return SPLIT_CUSTOM_AMOUNTS

        split_data = context.user_data["split_data"]
        current_index = split_data["current_friend_index"]

        # Store amount
        if current_index == 0:
            # User's amount
            split_data["custom_amounts"]["me"] = amount
            split_data["current_friend_index"] = 1

            # Ask for first friend
            selected = split_data["selected_friends"]
            if len(selected) > 0:
                friend = selected[0]
                total = split_data["amount"]
                remaining = total - amount

                await update.message.reply_text(
                    f"✅ Your share: ₹{amount}\n"
                    f"Remaining: ₹{remaining}\n\n"
                    f"💵 What's {friend['name']}'s share?"
                )
                return SPLIT_CUSTOM_AMOUNTS
        else:
            # Friend's amount
            selected = split_data["selected_friends"]
            friend_index = current_index - 1

            if friend_index < len(selected):
                friend = selected[friend_index]
                split_data["custom_amounts"][friend["id"]] = amount

                # Check if we have more friends
                if friend_index + 1 < len(selected):
                    split_data["current_friend_index"] += 1
                    next_friend = selected[friend_index + 1]

                    # Calculate remaining
                    total = split_data["amount"]
                    allocated = split_data["custom_amounts"].get(
                        "me", Decimal(0)
                    ) + sum(
                        v for k, v in split_data["custom_amounts"].items() if k != "me"
                    )
                    remaining = total - allocated

                    await update.message.reply_text(
                        f"✅ {friend['name']}'s share: ₹{amount}\n"
                        f"Remaining: ₹{remaining}\n\n"
                        f"💵 What's {next_friend['name']}'s share?"
                    )
                    return SPLIT_CUSTOM_AMOUNTS
                else:
                    # All amounts entered, verify total
                    total = split_data["amount"]
                    allocated = split_data["custom_amounts"].get(
                        "me", Decimal(0)
                    ) + sum(
                        v for k, v in split_data["custom_amounts"].items() if k != "me"
                    )

                    if abs(allocated - total) > Decimal("0.01"):
                        await update.message.reply_text(
                            f"❌ Amounts don't match!\n"
                            f"Total: ₹{total}\n"
                            f"Allocated: ₹{allocated}\n"
                            f"Difference: ₹{abs(total - allocated)}\n\n"
                            "❌ Cancelling split. Please start over with /split"
                        )
                        return ConversationHandler.END

                    # Ask for description
                    await update.message.reply_text(
                        f"✅ All amounts entered!\n\n"
                        f"📝 What's this expense for?\n"
                        f"Example: Dinner at restaurant"
                    )
                    return SPLIT_DESCRIPTION

    except (ValueError, Exception) as e:
        await update.message.reply_text(f"❌ Invalid amount. Please enter a number:")
        return SPLIT_CUSTOM_AMOUNTS


async def split_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle description and create the split"""
    description = update.message.text.strip()

    if not description:
        await update.message.reply_text("❌ Description cannot be empty. Try again:")
        return SPLIT_DESCRIPTION

    # Get all data
    db_user_id = uuid.UUID(context.user_data["db_user_id"])
    split_data = context.user_data["split_data"]
    total_amount = split_data["amount"]
    method = split_data["method"]
    selected_friends = split_data["selected_friends"]

    with Session(engine) as session:
        db_user = session.get(User, db_user_id)

        if not db_user:
            await update.message.reply_text("❌ User not found.")
            return ConversationHandler.END

        # Create split
        split = ExpenseSplit(
            user_id=db_user_id,
            total_amount=total_amount,
            description=description,
            split_method=method,
            paid_by_user=True,
        )
        session.add(split)
        session.flush()

        # Calculate shares
        if method == "equal":
            total_people = len(selected_friends) + 1
            share_amount = total_amount / total_people

            # User's share
            user_participant = SplitParticipant(
                expense_split_id=split.id,
                participant_type="self",
                participant_id=db_user_id,
                participant_name=db_user.first_name or "You",
                share_amount=share_amount,
                paid_amount=share_amount,
                status="settled",
            )
            session.add(user_participant)

            # Friends' shares
            for friend_data in selected_friends:
                friend = session.get(Friend, uuid.UUID(friend_data["id"]))
                if friend:
                    participant = SplitParticipant(
                        expense_split_id=split.id,
                        participant_type="friend",
                        participant_id=friend.id,
                        participant_name=friend.friend_name,
                        share_amount=share_amount,
                        paid_amount=Decimal(0),
                        status="pending",
                    )
                    session.add(participant)
        else:
            # Custom amounts
            custom_amounts = split_data["custom_amounts"]
            user_share = custom_amounts.get("me", Decimal(0))

            # User's share
            user_participant = SplitParticipant(
                expense_split_id=split.id,
                participant_type="self",
                participant_id=db_user_id,
                participant_name=db_user.first_name or "You",
                share_amount=user_share,
                paid_amount=user_share,
                status="settled",
            )
            session.add(user_participant)

            # Friends' shares
            for friend_data in selected_friends:
                friend = session.get(Friend, uuid.UUID(friend_data["id"]))
                if friend:
                    friend_share = custom_amounts.get(friend_data["id"], Decimal(0))
                    participant = SplitParticipant(
                        expense_split_id=split.id,
                        participant_type="friend",
                        participant_id=friend.id,
                        participant_name=friend.friend_name,
                        share_amount=friend_share,
                        paid_amount=Decimal(0),
                        status="pending",
                    )
                    session.add(participant)

        session.commit()

        # Create success message
        text = f"✅ <b>Split Created!</b>\n\n"
        text += f"💰 Total: ₹{total_amount}\n"
        text += f"📝 {description}\n"
        text += f"🔧 Method: {method.title()}\n\n"
        text += f"<b>Breakdown:</b>\n"

        if method == "equal":
            text += f"• {db_user.first_name} (You): ₹{share_amount:.2f} ✅ Paid\n"
            for friend_data in selected_friends:
                text += f"• {friend_data['name']}: ₹{share_amount:.2f} ⏳ Pending\n"
        else:
            text += f"• {db_user.first_name} (You): ₹{user_share:.2f} ✅ Paid\n"
            for friend_data in selected_friends:
                friend_share = custom_amounts.get(friend_data["id"], Decimal(0))
                text += f"• {friend_data['name']}: ₹{friend_share:.2f} ⏳ Pending\n"

        text += f"\n💡 Use /splits to view all splits\n"
        text += f"Split ID: <code>{split.id}</code>"

        await update.message.reply_text(text, parse_mode="HTML")

    # Clear context
    context.user_data.clear()
    return ConversationHandler.END


async def split_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel the conversation"""
    context.user_data.clear()
    await update.message.reply_text("❌ Split creation cancelled.")
    return ConversationHandler.END


# Create the conversation handler
split_conversation = ConversationHandler(
    entry_points=[CommandHandler("split", split_start)],
    states={
        SPLIT_AMOUNT: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, split_amount),
            CommandHandler("cancel", split_cancel),
        ],
        SPLIT_METHOD: [CallbackQueryHandler(split_method, pattern="^split_")],
        SPLIT_FRIENDS: [
            CallbackQueryHandler(split_friends, pattern="^(friend_|split_)")
        ],
        SPLIT_CUSTOM_AMOUNTS: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, split_custom_amounts),
            CommandHandler("cancel", split_cancel),
        ],
        SPLIT_DESCRIPTION: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, split_description),
            CommandHandler("cancel", split_cancel),
        ],
    },
    fallbacks=[
        CommandHandler("cancel", split_cancel),
        CallbackQueryHandler(split_cancel, pattern="^split_cancel$"),
    ],
)


# ==================== RECURRING PAYMENT CONVERSATION ====================

# Conversation states for recurring payment creation
(
    RECURRING_NAME,
    RECURRING_AMOUNT,
    RECURRING_FREQUENCY,
    RECURRING_BILLING_DAY,
    RECURRING_CARD,
) = range(5)


async def recurring_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start the recurring payment creation conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        # Store user in context
        context.user_data["db_user_id"] = str(db_user.id)
        context.user_data["recurring_data"] = {}

    await update.message.reply_text(
        "🔄 <b>Add Recurring Payment</b>\n\n"
        "What's the service name?\n"
        "Example: Netflix, Spotify, Amazon Prime\n\n"
        "Or /cancel to stop",
        parse_mode="HTML",
    )
    return RECURRING_NAME


async def recurring_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle service name input"""
    service_name = update.message.text.strip()

    if not service_name or len(service_name) < 2:
        await update.message.reply_text(
            "❌ Please enter a valid service name. Try again:"
        )
        return RECURRING_NAME

    context.user_data["recurring_data"]["service_name"] = service_name

    await update.message.reply_text(
        f"📝 Service: <b>{service_name}</b>\n\n"
        "💰 What's the monthly amount?\n"
        "Example: 199",
        parse_mode="HTML",
    )
    return RECURRING_AMOUNT


async def recurring_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle amount input"""
    try:
        amount = Decimal(update.message.text.strip())
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive. Try again:")
            return RECURRING_AMOUNT

        context.user_data["recurring_data"]["amount"] = amount

        # Ask for frequency
        keyboard = [
            [
                InlineKeyboardButton(
                    "📅 Monthly", callback_data="recurring_freq_monthly"
                )
            ],
            [InlineKeyboardButton("📆 Yearly", callback_data="recurring_freq_yearly")],
            [
                InlineKeyboardButton(
                    "� Quarterly", callback_data="recurring_freq_quarterly"
                )
            ],
            [InlineKeyboardButton("❌ Cancel", callback_data="recurring_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"💰 Amount: ₹{amount}\n\n" "How often is this charged?",
            reply_markup=reply_markup,
        )
        return RECURRING_FREQUENCY

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid amount. Please enter a number:")
        return RECURRING_AMOUNT


async def recurring_frequency(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle frequency selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "recurring_cancel":
        context.user_data.clear()
        await query.edit_message_text("❌ Recurring payment creation cancelled.")
        return ConversationHandler.END

    frequency = query.data.replace("recurring_freq_", "")
    context.user_data["recurring_data"]["frequency"] = frequency

    freq_text = {"monthly": "Monthly", "yearly": "Yearly", "quarterly": "Quarterly"}[
        frequency
    ]

    await query.edit_message_text(
        f"📅 Frequency: <b>{freq_text}</b>\n\n"
        "What day of the month is it charged?\n"
        "Enter a number (1-31, or 0 for last day of month)\n"
        "Example: 15",
        parse_mode="HTML",
    )
    return RECURRING_BILLING_DAY


async def recurring_billing_day(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle billing day input"""
    try:
        billing_day = int(update.message.text.strip())
        if billing_day < 0 or billing_day > 31:
            await update.message.reply_text(
                "❌ Please enter a number between 0 and 31:\n" "(0 = last day of month)"
            )
            return RECURRING_BILLING_DAY

        context.user_data["recurring_data"]["billing_day"] = billing_day

        # Get user's cards
        user_id = uuid.UUID(context.user_data["db_user_id"])

        with Session(engine) as session:
            from app.models.credit_card import CreditCard

            cards = session.exec(
                select(CreditCard).where(
                    CreditCard.user_id == user_id, CreditCard.is_active == True
                )
            ).all()

            keyboard = []

            if cards:
                for card in cards:
                    keyboard.append(
                        [
                            InlineKeyboardButton(
                                f"💳 {card.card_name} (••{card.last_4_digits})",
                                callback_data=f"recurring_card_{card.id}",
                            )
                        ]
                    )

            # Add "No Card" option
            keyboard.append(
                [
                    InlineKeyboardButton(
                        "❌ No Card / Other Payment",
                        callback_data="recurring_card_none",
                    )
                ]
            )
            keyboard.append(
                [InlineKeyboardButton("🔙 Cancel", callback_data="recurring_cancel")]
            )

            reply_markup = InlineKeyboardMarkup(keyboard)

            day_text = "last day" if billing_day == 0 else f"day {billing_day}"

            await update.message.reply_text(
                f"📆 Billing Day: <b>{day_text}</b>\n\n"
                "Which card is used for this payment?",
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
            return RECURRING_CARD

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid day. Please enter a number (1-31):")
        return RECURRING_BILLING_DAY


async def recurring_card(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle card selection and create recurring payment"""
    query = update.callback_query
    await query.answer()

    if query.data == "recurring_cancel":
        context.user_data.clear()
        await query.edit_message_text("❌ Recurring payment creation cancelled.")
        return ConversationHandler.END

    # Get card ID or None
    card_id = None
    if query.data != "recurring_card_none":
        card_id = uuid.UUID(query.data.replace("recurring_card_", ""))

    # Create recurring payment
    user_id = uuid.UUID(context.user_data["db_user_id"])
    data = context.user_data["recurring_data"]

    with Session(engine) as session:
        from app.models.recurring_payment import RecurringPayment
        from datetime import date, timedelta
        from dateutil.relativedelta import relativedelta

        # Calculate next billing date
        today = date.today()
        billing_day = data["billing_day"]

        if billing_day == 0:
            # Last day of current month
            next_month = today.replace(day=1) + relativedelta(months=1)
            next_billing = next_month - timedelta(days=1)
        else:
            try:
                next_billing = today.replace(day=billing_day)
                if next_billing <= today:
                    next_billing = next_billing + relativedelta(months=1)
            except ValueError:
                # Invalid day for this month (e.g., Feb 31)
                next_month = today.replace(day=1) + relativedelta(months=1)
                next_billing = next_month - timedelta(days=1)

        recurring = RecurringPayment(
            id=uuid.uuid4(),
            user_id=user_id,
            credit_card_id=card_id,
            service_name=data["service_name"],
            amount=data["amount"],
            billing_frequency=data["frequency"],
            billing_day=billing_day,
            start_date=today,
            next_billing_date=next_billing,
            status="active",
            reminder_enabled=True,
            reminder_days_before=1,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        session.add(recurring)
        session.commit()

        # Get card name if selected
        card_text = "Other Payment Method"
        if card_id:
            from app.models.credit_card import CreditCard

            card = session.get(CreditCard, card_id)
            if card:
                card_text = f"{card.card_name} (••{card.last_4_digits})"

        freq_text = {
            "monthly": "Monthly",
            "yearly": "Yearly",
            "quarterly": "Quarterly",
        }[data["frequency"]]

        day_text = "last day" if billing_day == 0 else f"day {billing_day}"

        await query.edit_message_text(
            f"✅ <b>Recurring Payment Added!</b>\n\n"
            f"📝 Service: {data['service_name']}\n"
            f"💰 Amount: ₹{data['amount']}\n"
            f"📅 Frequency: {freq_text}\n"
            f"📆 Billing Day: {day_text}\n"
            f"💳 Payment Method: {card_text}\n"
            f"🔔 Next Billing: {next_billing.strftime('%d %b %Y')}\n\n"
            f"You'll receive reminders 1 day before billing.\n"
            f"Use /recurring to view all subscriptions.",
            parse_mode="HTML",
        )

    context.user_data.clear()
    return ConversationHandler.END


async def recurring_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel the recurring payment conversation"""
    context.user_data.clear()
    await update.message.reply_text("❌ Recurring payment creation cancelled.")
    return ConversationHandler.END


# Create the recurring payment conversation handler
recurring_conversation = ConversationHandler(
    entry_points=[CommandHandler("addrecurring", recurring_start)],
    states={
        RECURRING_NAME: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recurring_name),
            CommandHandler("cancel", recurring_cancel),
        ],
        RECURRING_AMOUNT: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recurring_amount),
            CommandHandler("cancel", recurring_cancel),
        ],
        RECURRING_FREQUENCY: [
            CallbackQueryHandler(recurring_frequency, pattern="^recurring_"),
        ],
        RECURRING_BILLING_DAY: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, recurring_billing_day),
            CommandHandler("cancel", recurring_cancel),
        ],
        RECURRING_CARD: [CallbackQueryHandler(recurring_card, pattern="^recurring_")],
    },
    fallbacks=[
        CommandHandler("cancel", recurring_cancel),
        CallbackQueryHandler(recurring_cancel, pattern="^recurring_cancel$"),
    ],
)
