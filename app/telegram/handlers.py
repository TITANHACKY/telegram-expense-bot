"""
Telegram bot handlers registration
Registers all command and callback handlers
"""

import uuid
from datetime import datetime

from sqlmodel import Session, select
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from app.database import engine
from app.models.transaction import Transaction
from app.models.user import User
from app.services.transaction_service import TransactionService
from app.telegram.commands import (
    add_transaction_command,
    addcard_command,
    addfriend_command,
    addpast_command,
    balances_command,
    borrow_command,
    budgetstatus_command,
    cancel_command,
    cards_command,
    cardusage_command,
    categories_command,
    export_command,
    friendpaid_command,
    friendpaidpast_command,
    friends_command,
    handle_markassettled_confirmation,
    help_command,
    lend_command,
    markassettled_command,
    recordsettlement_command,
    recurring_command,
    search_command,
    setbudget_command,
    settings_command,
    settle_command,
    settlewith_command,
    splitpast_command,
    splits_command,
    start_command,
    stats_command,
    transactions_command,
    trends_command,
)
from app.telegram.conversations import recurring_conversation, split_conversation
from app.telegram.features.emis import (
    deleteemi_conv_handler,
    emi_conv_handler,
    emipay_conv_handler,
    emis_command,
)

# Import new feature handlers
from app.telegram.features.loans import (
    deleteloan_conv_handler,
    loan_conv_handler,
    loan_repay_conv_handler,
    loans_command,
)
from app.telegram.features.transfers_wallets import (
    transfer_command,
    wallet_add_command,
    wallet_load_command,
    wallets_command,
)
from app.telegram.keyboards import get_settings_keyboard
from app.telegram.smart_handlers import (
    handle_amount_message,
    handle_followup_message,
    handle_quick_action,
    handle_settlement_direction,
    handle_split_method_selection,
)


async def button_callback(update, context):
    """
    Handle all inline button callbacks
    """
    query = update.callback_query
    await query.answer()

    # Parse callback data
    data = query.data

    if data.startswith("cat_"):
        # Category selection
        category_id = data.replace("cat_", "")

        # Get pending transaction from context (support both regular and past transactions)
        pending_txn = context.user_data.get(
            "pending_transaction"
        ) or context.user_data.get("pending_past_transaction")
        if pending_txn:
            user = update.effective_user

            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()

                if db_user:
                    # Determine transaction type (default to debit/expense)
                    transaction_type = pending_txn.get("transaction_type", "debit")

                    # Parse category_id
                    parsed_category_id = None
                    if category_id and category_id != "none":
                        try:
                            parsed_category_id = uuid.UUID(category_id)
                        except ValueError:
                            # Invalid UUID, leave as None
                            pass

                    # Create transaction
                    transaction = TransactionService.create_transaction(
                        session=session,
                        user_id=db_user.id,
                        amount=pending_txn["amount"],
                        merchant=pending_txn["merchant"],
                        description=pending_txn.get(
                            "description", pending_txn["merchant"]
                        ),
                        transaction_type=transaction_type,
                        transaction_date=pending_txn["transaction_date"],
                        category_id=parsed_category_id,
                        source="manual",
                    )

                    # Clear pending transactions
                    context.user_data.pop("pending_transaction", None)
                    context.user_data.pop("pending_past_transaction", None)
                    context.user_data.pop("quick_amount", None)
                    context.user_data.pop("quick_description", None)

                    # Format date display
                    date_str = transaction.transaction_date.strftime("%d %b %Y")

                    # Show appropriate success message based on type
                    if transaction_type == "credit":
                        emoji = "💰"
                        type_label = "Income"
                    else:
                        emoji = "💸"
                        type_label = "Expense"

                    await query.edit_message_text(
                        f"✅ {type_label} added successfully!\n\n"
                        f"Date: {date_str}\n"
                        f"Amount: ₹{transaction.amount}\n"
                        f"Merchant: {transaction.merchant}\n"
                        f"Description: {transaction.description or transaction.merchant}"
                    )
                else:
                    await query.edit_message_text("❌ User not found.")
        else:
            await query.edit_message_text("❌ No pending transaction found.")

    elif data.startswith("date_"):
        # Date selection (today or past)
        date_option = data.replace("date_", "")
        
        pending_data = context.user_data.get("pending_quick_expense")
        if not pending_data:
            await query.edit_message_text("❌ No pending transaction found.")
            return
        
        if date_option == "today":
            # Set today's date and show category selection
            from app.telegram.keyboards import get_category_keyboard
            
            pending_data["transaction_date"] = datetime.utcnow()
            context.user_data["pending_transaction"] = pending_data
            context.user_data.pop("pending_quick_expense", None)
            
            keyboard = get_category_keyboard()
            
            transaction_type = pending_data.get("transaction_type", "debit")
            if transaction_type == "credit":
                emoji = "💰"
                type_label = "Income"
            else:
                emoji = "💸"
                type_label = "Expense"
            
            await query.edit_message_text(
                f"{emoji} <b>Add {type_label}</b>\n"
                f"Amount: ₹{pending_data['amount']}\n"
                f"Date: Today\n\n"
                "Select a category:",
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        elif date_option == "past":
            # Show calendar for past date selection
            from app.telegram.keyboards import get_calendar_keyboard
            
            now = datetime.now()
            keyboard = get_calendar_keyboard(now.year, now.month)
            
            await query.edit_message_text(
                "📆 <b>Select a past date:</b>",
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        elif date_option == "cancel":
            context.user_data.pop("pending_quick_expense", None)
            context.user_data.pop("quick_amount", None)
            context.user_data.pop("quick_description", None)
            await query.edit_message_text("❌ Cancelled.")

    elif data.startswith("cal_"):
        # Calendar navigation and date selection
        from app.telegram.keyboards import get_calendar_keyboard, get_category_keyboard
        
        pending_data = context.user_data.get("pending_quick_expense")
        if not pending_data:
            await query.edit_message_text("❌ No pending transaction found.")
            return
        
        if data == "cal_ignore":
            # Ignore clicks on non-interactive elements
            await query.answer()
            return
        elif data == "cal_cancel":
            # Cancel and go back
            context.user_data.pop("pending_quick_expense", None)
            context.user_data.pop("quick_amount", None)
            context.user_data.pop("quick_description", None)
            await query.edit_message_text("❌ Cancelled.")
        elif data == "cal_today":
            # Select today's date
            pending_data["transaction_date"] = datetime.utcnow()
            context.user_data["pending_transaction"] = pending_data
            context.user_data.pop("pending_quick_expense", None)
            
            keyboard = get_category_keyboard()
            
            transaction_type = pending_data.get("transaction_type", "debit")
            if transaction_type == "credit":
                emoji = "💰"
                type_label = "Income"
            else:
                emoji = "💸"
                type_label = "Expense"
            
            await query.edit_message_text(
                f"{emoji} <b>Add {type_label}</b>\n"
                f"Amount: ₹{pending_data['amount']}\n"
                f"Date: Today\n\n"
                "Select a category:",
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        elif data.startswith("cal_prev_") or data.startswith("cal_next_"):
            # Navigate to previous/next month
            parts = data.split("_")
            year = int(parts[2])
            month = int(parts[3])
            
            if data.startswith("cal_prev_"):
                # Previous month
                month -= 1
                if month < 1:
                    month = 12
                    year -= 1
            else:
                # Next month
                month += 1
                if month > 12:
                    month = 1
                    year += 1
            
            keyboard = get_calendar_keyboard(year, month)
            await query.edit_message_text(
                "📆 <b>Select a past date:</b>",
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        elif data.startswith("cal_day_"):
            # Day selected
            parts = data.split("_")
            year = int(parts[2])
            month = int(parts[3])
            day = int(parts[4])
            
            # Create datetime for selected date
            selected_date = datetime(year, month, day)
            
            # Store in pending transaction
            pending_data["transaction_date"] = selected_date
            context.user_data["pending_transaction"] = pending_data
            context.user_data.pop("pending_quick_expense", None)
            
            keyboard = get_category_keyboard()
            
            transaction_type = pending_data.get("transaction_type", "debit")
            if transaction_type == "credit":
                emoji = "💰"
                type_label = "Income"
            else:
                emoji = "💸"
                type_label = "Expense"
            
            date_str = selected_date.strftime("%d %b %Y")
            
            await query.edit_message_text(
                f"{emoji} <b>Add {type_label}</b>\n"
                f"Amount: ₹{pending_data['amount']}\n"
                f"Date: {date_str}\n\n"
                "Select a category:",
                parse_mode="HTML",
                reply_markup=keyboard,
            )

    elif data.startswith("confirm_"):
        # Confirm transaction from email
        transaction_id = data.replace("confirm_", "")

        with Session(engine) as session:
            transaction = session.get(Transaction, uuid.UUID(transaction_id))

            if transaction:
                # Mark as confirmed (you could add a confirmed field to the model)
                await query.edit_message_text(
                    f"✅ Transaction confirmed!\n\n"
                    f"Amount: ₹{transaction.amount}\n"
                    f"Merchant: {transaction.merchant}"
                )
            else:
                await query.edit_message_text("❌ Transaction not found.")

    elif data.startswith("edit_"):
        # Edit transaction - Show edit menu
        transaction_id = data.replace("edit_", "")

        with Session(engine) as session:
            transaction = session.get(Transaction, uuid.UUID(transaction_id))

            if not transaction:
                await query.edit_message_text("❌ Transaction not found.")
                return

            # Store transaction ID for editing
            context.user_data["editing_transaction_id"] = str(transaction.id)

            # Get category name
            from app.models.transaction import TransactionCategory

            category_name = "None"
            if transaction.category_id:
                category = session.get(TransactionCategory, transaction.category_id)
                if category:
                    category_name = category.category_name

            # Create edit menu
            keyboard = [
                [
                    InlineKeyboardButton(
                        "💰 Edit Amount",
                        callback_data=f"editfield_amount_{transaction.id}",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🏪 Edit Merchant",
                        callback_data=f"editfield_merchant_{transaction.id}",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "📁 Edit Category",
                        callback_data=f"editfield_category_{transaction.id}",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "📅 Edit Date", callback_data=f"editfield_date_{transaction.id}"
                    )
                ],
                [InlineKeyboardButton("❌ Cancel", callback_data="editcancel")],
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text(
                f"✏️ <b>Edit Transaction</b>\n\n"
                f"Amount: ₹{transaction.amount}\n"
                f"Merchant: {transaction.merchant}\n"
                f"Category: {category_name}\n"
                f"Date: {transaction.transaction_date.strftime('%d %b %Y')}\n\n"
                f"What would you like to edit?",
                reply_markup=reply_markup,
                parse_mode="HTML",
            )

    elif data.startswith("reject_"):
        # Reject transaction
        transaction_id = data.replace("reject_", "")

        with Session(engine) as session:
            transaction_service = TransactionService(session)
            success = transaction_service.delete_transaction(uuid.UUID(transaction_id))

            if success:
                await query.edit_message_text("❌ Transaction rejected and removed.")
            else:
                await query.edit_message_text("❌ Transaction not found.")

    elif data.startswith("editfield_"):
        # Edit specific field
        parts = data.replace("editfield_", "").split("_")
        field = parts[0]
        transaction_id = parts[1]

        context.user_data["editing_field"] = field
        context.user_data["editing_transaction_id"] = transaction_id

        if field == "amount":
            await query.edit_message_text("💰 Enter new amount:")
            context.user_data["awaiting_edit_amount"] = True
        elif field == "merchant":
            await query.edit_message_text("🏪 Enter new merchant name:")
            context.user_data["awaiting_edit_merchant"] = True
        elif field == "category":
            # Show category keyboard
            from app.telegram.keyboards import get_category_keyboard

            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    keyboard = get_category_keyboard(db_user.id, session)
                    await query.edit_message_text(
                        "📁 Select new category:", reply_markup=keyboard
                    )
                    context.user_data["awaiting_edit_category"] = True
        elif field == "date":
            await query.edit_message_text(
                "📅 Enter new date (format: YYYY-MM-DD or DD/MM/YYYY):"
            )
            context.user_data["awaiting_edit_date"] = True

    elif data == "editcancel":
        # Cancel editing
        context.user_data.pop("editing_transaction_id", None)
        context.user_data.pop("editing_field", None)
        await query.edit_message_text("❌ Edit cancelled.")

    elif data.startswith("deletetxn_"):
        # Delete transaction confirmation
        transaction_id = data.replace("deletetxn_", "")

        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Yes, Delete", callback_data=f"confirmdelete_{transaction_id}"
                )
            ],
            [InlineKeyboardButton("❌ No, Cancel", callback_data="canceldelete")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "⚠️ Are you sure you want to delete this transaction?\n\n"
            "This action cannot be undone.",
            reply_markup=reply_markup,
        )

    elif data.startswith("confirmdelete_"):
        # Confirm delete transaction
        transaction_id = data.replace("confirmdelete_", "")

        with Session(engine) as session:
            transaction_service = TransactionService(session)
            success = transaction_service.delete_transaction(uuid.UUID(transaction_id))

            if success:
                await query.edit_message_text("✅ Transaction deleted successfully.")
            else:
                await query.edit_message_text("❌ Transaction not found.")

    elif data == "canceldelete":
        await query.edit_message_text("❌ Deletion cancelled.")

    elif data.startswith("split_"):
        # Split expense actions
        action = data.replace("split_", "")
        await query.edit_message_text(f"Split method: {action}")

    elif data.startswith("settlewith_"):
        # Settle all splits with a specific friend
        from decimal import Decimal

        from app.models.split import ExpenseSplit, SplitParticipant

        friend_name = data.replace("settlewith_", "")
        user = update.effective_user

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if not db_user:
                await query.edit_message_text("❌ User not found.")
                return

            # Find friend
            from app.models.friend import Friend

            friend = session.exec(
                select(Friend).where(
                    Friend.user_id == db_user.id,
                    Friend.friend_name == friend_name,
                )
            ).first()

            if not friend:
                await query.edit_message_text(f"❌ Friend '{friend_name}' not found.")
                return

            # Find all active splits with this friend
            active_splits = session.exec(
                select(ExpenseSplit).where(
                    ExpenseSplit.user_id == db_user.id, ExpenseSplit.status == "active"
                )
            ).all()

            total_settled = Decimal(0)
            splits_settled = 0

            for split in active_splits:
                # Find friend's participation in this split
                participant = session.exec(
                    select(SplitParticipant).where(
                        SplitParticipant.expense_split_id == split.id,
                        SplitParticipant.participant_id == friend.id,
                        SplitParticipant.status != "settled",
                    )
                ).first()

                if participant:
                    # Mark as settled
                    owed = participant.share_amount - participant.paid_amount
                    participant.paid_amount = participant.share_amount
                    participant.status = "settled"
                    session.add(participant)

                    total_settled += owed
                    splits_settled += 1

                    # Check if all participants in this split are settled
                    all_participants = session.exec(
                        select(SplitParticipant).where(
                            SplitParticipant.expense_split_id == split.id
                        )
                    ).all()

                    if all(p.status == "settled" for p in all_participants):
                        split.status = "settled"

                        split.updated_at = datetime.utcnow()
                        session.add(split)

            session.commit()

            if splits_settled > 0:
                await query.edit_message_text(
                    f"✅ <b>Settled with {friend.friend_name}!</b>\n\n"
                    f"💰 Total amount: ₹{total_settled:.2f}\n"
                    f"📊 Splits settled: {splits_settled}",
                    parse_mode="HTML",
                )
            else:
                await query.edit_message_text(
                    f"ℹ️ No pending splits found with {friend.friend_name}."
                )

    elif data.startswith("settle_"):
        # Settlement actions
        await query.edit_message_text("Settlement - TODO: Implement settlement flow")

    elif data.startswith("settings_"):
        # Settings actions
        setting = data.replace("settings_", "")
        user = update.effective_user

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if not db_user:
                await query.edit_message_text("❌ User not found.")
                return

            if setting == "timezone":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🇮🇳 Asia/Kolkata", callback_data="tz_Asia/Kolkata"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "🇺🇸 America/New_York", callback_data="tz_America/New_York"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "🇬🇧 Europe/London", callback_data="tz_Europe/London"
                        )
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    "🌍 <b>Select Timezone:</b>\n\n" f"Current: {db_user.timezone}",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )

            elif setting == "currency":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "₹ INR (Indian Rupee)", callback_data="curr_INR"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "$ USD (US Dollar)", callback_data="curr_USD"
                        )
                    ],
                    [InlineKeyboardButton("€ EUR (Euro)", callback_data="curr_EUR")],
                    [
                        InlineKeyboardButton(
                            "£ GBP (British Pound)", callback_data="curr_GBP"
                        )
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    "💱 <b>Select Currency:</b>\n\n"
                    f"Current: {db_user.default_currency}",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )

            elif setting == "notifications":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🔔 Enable All", callback_data="notif_enable_all"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "🔕 Disable All", callback_data="notif_disable_all"
                        )
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    "🔔 <b>Notification Settings:</b>\n\n"
                    "Configure your notification preferences",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )

            elif setting == "about":
                await query.edit_message_text(
                    "ℹ️ <b>Expense Management Bot</b>\n\n"
                    "Version: 1.0.0\n"
                    "Built with python-telegram-bot & FastAPI\n\n"
                    "<b>Features:</b>\n"
                    "• Transaction tracking\n"
                    "• Multi-card management\n"
                    "• Email sync (Gmail)\n"
                    "• Friend debt tracking\n"
                    "• Expense splitting\n"
                    "• Analytics & reports\n\n"
                    "Developed for personal finance management",
                    parse_mode="HTML",
                )

            elif setting == "categories":
                from app.models.transaction import TransactionCategory

                categories = session.exec(
                    select(TransactionCategory).where(
                        TransactionCategory.user_id == db_user.id
                    )
                ).all()

                text = "🗂️ <b>Category Settings</b>\n\n"
                if categories:
                    text += f"You have {len(categories)} custom categories:\n\n"
                    for cat in categories[:5]:  # Show first 5
                        text += f"• {cat.name}\n"
                    if len(categories) > 5:
                        text += f"\n... and {len(categories) - 5} more\n"
                else:
                    text += "No custom categories yet.\n"

                text += "\nUse /categories to view spending by category.\n"
                text += "Use /addcategory to create custom categories."

                keyboard = [
                    [
                        InlineKeyboardButton(
                            "📊 View Categories", callback_data="category_view_all"
                        )
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard)
                )

            elif setting == "cards":
                from app.models.credit_card import CreditCard

                cards = session.exec(
                    select(CreditCard).where(
                        CreditCard.user_id == db_user.id, CreditCard.is_active == True
                    )
                ).all()

                text = "💳 <b>Card Settings</b>\n\n"
                if cards:
                    text += f"You have {len(cards)} card(s) configured:\n\n"
                    for card in cards:
                        text += f"• {card.card_name} (*{card.last_4_digits})\n"
                else:
                    text += "No cards configured yet.\n"

                text += "\nUse /cards to view and manage your cards.\n"
                text += "Use /addcard to add a new card."

                keyboard = [
                    [
                        InlineKeyboardButton(
                            "➕ Add Card", callback_data="card_add_new"
                        ),
                        InlineKeyboardButton(
                            "💳 View Cards", callback_data="menu_cards"
                        ),
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard)
                )

            elif setting == "export":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "📊 Export to Excel", callback_data="export_excel"
                        ),
                    ],
                    [
                        InlineKeyboardButton(
                            "📄 Export CSV", callback_data="export_csv"
                        ),
                        InlineKeyboardButton(
                            "📑 Export PDF", callback_data="export_pdf"
                        ),
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    "📤 <b>Export Data</b>\n\n"
                    "Export your transaction data in various formats.\n\n"
                    "Use /export to export all transactions to Excel.",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )

            elif setting == "email":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "➕ Connect Gmail", callback_data="email_connect_gmail"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "📧 View Accounts", callback_data="email_view_accounts"
                        )
                    ],
                    [InlineKeyboardButton("🔙 Back", callback_data="settings_back")],
                ]
                await query.edit_message_text(
                    "📧 <b>Email Settings</b>\n\n"
                    "Connect your email accounts to automatically track transactions.\n\n"
                    "Supported providers:\n• Gmail\n• Outlook (coming soon)",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )

            elif setting == "back":
                keyboard_markup = get_settings_keyboard()
                await query.edit_message_text(
                    "⚙️ <b>Settings</b>\n\n"
                    f"Timezone: {db_user.timezone}\n"
                    f"Currency: {db_user.default_currency}\n"
                    f"Language: {db_user.language}\n\n"
                    "Choose a setting to configure:",
                    parse_mode="HTML",
                    reply_markup=keyboard_markup,
                )

            else:
                await query.edit_message_text(
                    f"⚙️ <b>{setting.title()} Settings</b>\n\n"
                    "This feature is coming soon!",
                    parse_mode="HTML",
                )

    elif data.startswith("tz_"):
        # Timezone selection
        timezone = data.replace("tz_", "")
        user = update.effective_user

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                db_user.timezone = timezone
                session.add(db_user)
                session.commit()

                await query.edit_message_text(
                    f"✅ Timezone updated to {timezone}", parse_mode="HTML"
                )

    elif data.startswith("curr_"):
        # Currency selection
        currency = data.replace("curr_", "")
        user = update.effective_user

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                db_user.default_currency = currency
                session.add(db_user)
                session.commit()

                await query.edit_message_text(
                    f"✅ Currency updated to {currency}", parse_mode="HTML"
                )

    # === NEW UI IMPROVEMENT HANDLERS ===

    elif data.startswith("menu_"):
        # Main menu actions
        from app.telegram.keyboards import get_main_menu_keyboard

        action = data.replace("menu_", "")
        user = update.effective_user

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if not db_user:
                await query.edit_message_text(
                    "❌ User not found. Please use /start first."
                )
                return

            if action == "add_expense":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🔙 Back to Menu", callback_data="back_to_menu"
                        )
                    ]
                ]
                await query.edit_message_text(
                    "💰 <b>Add Expense</b>\n\n"
                    "Use /add &lt;amount&gt; &lt;merchant&gt; to add a transaction.\n"
                    "Example: /add 500 Starbucks",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )
            elif action == "view_cards" or action == "cards":
                from app.models.credit_card import CreditCard

                cards = session.exec(
                    select(CreditCard).where(
                        CreditCard.user_id == db_user.id, CreditCard.is_active == True
                    )
                ).all()

                if not cards:
                    keyboard = [
                        [
                            InlineKeyboardButton(
                                "➕ Add New Card", callback_data="card_add_new"
                            )
                        ],
                        [
                            InlineKeyboardButton(
                                "🔙 Back to Menu", callback_data="back_to_menu"
                            )
                        ],
                    ]
                    await query.edit_message_text(
                        "💳 No cards found.\n\n"
                        "Add your first card using the button below:",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
                else:
                    text = "💳 <b>Your Cards:</b>\n\n"
                    for i, card in enumerate(cards, 1):
                        text += f"<b>{i}. {card.card_name}</b> ({card.card_issuer})\n"
                        text += f"   Card: **** {card.last_4_digits}\n"
                        if card.monthly_limit:
                            used = card.current_balance or 0
                            utilization = (
                                (used / card.monthly_limit * 100)
                                if card.monthly_limit > 0
                                else 0
                            )
                            text += f"   Limit: ₹{card.monthly_limit:,.0f} | Used: ₹{used:,.0f} ({utilization:.0f}%)\n"
                        text += "\n"

                    keyboard = [
                        [
                            InlineKeyboardButton(
                                "🔙 Back to Menu", callback_data="back_to_menu"
                            )
                        ]
                    ]
                    await query.edit_message_text(
                        text,
                        parse_mode="HTML",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
            elif action == "friends":
                from app.models.friend import Friend

                friends = session.exec(
                    select(Friend).where(Friend.user_id == db_user.id)
                ).all()

                if not friends:
                    keyboard = [
                        [
                            InlineKeyboardButton(
                                "➕ Add New Friend", callback_data="friend_add_new"
                            )
                        ],
                        [
                            InlineKeyboardButton(
                                "🔙 Back to Menu", callback_data="back_to_menu"
                            )
                        ],
                    ]
                    await query.edit_message_text(
                        "👥 No friends found.\n\n"
                        "Add your first friend using the button below:",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
                else:
                    text = "👥 <b>Your Friends:</b>\n\n"
                    for i, friend in enumerate(friends, 1):
                        text += f"<b>{i}. {friend.friend_name}</b>\n"
                        if friend.friend_phone:
                            text += f"   📱 {friend.friend_phone}\n"
                        if friend.friend_upi:
                            text += f"   💳 {friend.friend_upi}\n"
                        text += "\n"

                    keyboard = [
                        [
                            InlineKeyboardButton(
                                "🔙 Back to Menu", callback_data="back_to_menu"
                            )
                        ]
                    ]
                    await query.edit_message_text(
                        text,
                        parse_mode="HTML",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
            elif action == "subscriptions" or action == "recurring":
                from app.models.recurring_payment import RecurringPayment

                subscriptions = session.exec(
                    select(RecurringPayment).where(
                        RecurringPayment.user_id == db_user.id,
                        RecurringPayment.status.in_(["active", "paused"]),
                    )
                ).all()

                if not subscriptions:
                    keyboard = [
                        [
                            InlineKeyboardButton(
                                "➕ Add Subscription", callback_data="recurring_add_new"
                            )
                        ],
                        [
                            InlineKeyboardButton(
                                "🔙 Back to Menu", callback_data="back_to_menu"
                            )
                        ],
                    ]
                    await query.edit_message_text(
                        "🔄 No subscriptions found.\n\n"
                        "Add your first subscription using /addrecurring or the button below:",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
                else:
                    text = "🔄 <b>Your Subscriptions:</b>\n\n"
                    for i, sub in enumerate(subscriptions, 1):
                        status_emoji = "✅" if sub.status == "active" else "⏸️"
                        text += f"{status_emoji} <b>{i}. {sub.service_name}</b>\n"
                        text += f"   ₹{sub.amount:,.0f} / {sub.billing_frequency}\n"
                        text += f"   Next billing: {sub.next_billing_date.strftime('%d %b %Y')}\n\n"

                    keyboard = [
                        [
                            InlineKeyboardButton(
                                "🔙 Back to Menu", callback_data="back_to_menu"
                            )
                        ]
                    ]
                    await query.edit_message_text(
                        text,
                        parse_mode="HTML",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
            elif action == "transactions":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🔙 Back to Menu", callback_data="back_to_menu"
                        )
                    ]
                ]
                await query.edit_message_text(
                    "📋 <b>Transactions</b>\n\n"
                    "Use /transactions to view your recent transactions.\n"
                    "Use /transactions 30 to view last 30 days.",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )
            elif action == "stats":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🔙 Back to Menu", callback_data="back_to_menu"
                        )
                    ]
                ]
                await query.edit_message_text(
                    "📊 <b>Statistics</b>\n\n"
                    "Use /stats to view your spending analytics.\n"
                    "Use /stats 30 for last 30 days.",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )
            elif action == "settings":

                keyboard_markup = get_settings_keyboard()
                await query.edit_message_text(
                    "⚙️ <b>Settings</b>\n\n"
                    f"Timezone: {db_user.timezone}\n"
                    f"Currency: {db_user.default_currency}\n"
                    f"Language: {db_user.language}\n\n"
                    "Choose a setting to configure:",
                    parse_mode="HTML",
                    reply_markup=keyboard_markup,
                )
            elif action == "help":
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🔙 Back to Menu", callback_data="back_to_menu"
                        )
                    ]
                ]
                await query.edit_message_text(
                    "📚 <b>Help</b>\n\n"
                    "Use /help to see all available commands and examples.",
                    parse_mode="HTML",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                )

    elif data == "back_to_menu":
        # Return to main menu
        from app.telegram.keyboards import get_main_menu_keyboard

        keyboard = get_main_menu_keyboard()
        await query.edit_message_text(
            "👋 <b>Main Menu</b>\n\n" "What would you like to do?",
            parse_mode="HTML",
            reply_markup=keyboard,
        )

    elif data == "export_excel":
        await query.answer("📊 Generating Excel file...")
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="settings_export")]]
        await query.edit_message_text(
            "📊 <b>Excel Export</b>\n\n"
            "Use /export command to generate and download your Excel file.\n\n"
            "This will include all your transactions with full details:\n"
            "• Date & Time\n"
            "• Amount & Category\n"
            "• Payment Method\n"
            "• Description",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "export_csv":
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="settings_export")]]
        await query.edit_message_text(
            "📄 <b>CSV Export</b>\n\n"
            "CSV export feature is coming soon!\n\n"
            "For now, use /export to get Excel format which can be opened in any spreadsheet application.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "export_pdf":
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="settings_export")]]
        await query.edit_message_text(
            "📑 <b>PDF Export</b>\n\n"
            "PDF export feature is coming soon!\n\n"
            "For now, use /export to get Excel format.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "category_view_all":
        user = update.effective_user
        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()
            if db_user:
                from app.models.transaction import TransactionCategory

                categories = session.exec(
                    select(TransactionCategory).where(
                        TransactionCategory.user_id == db_user.id
                    )
                ).all()

                text = "🗂️ <b>All Categories</b>\n\n"
                if categories:
                    for cat in categories:
                        text += f"• {cat.name}\n"
                else:
                    text += "No custom categories yet.\n\n"
                    text += "Use /addcategory to create your first category."

                keyboard = [
                    [
                        InlineKeyboardButton(
                            "🔙 Back", callback_data="settings_categories"
                        )
                    ]
                ]
                await query.edit_message_text(
                    text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard)
                )

    elif data.startswith("card_"):
        # Card action handlers
        from app.models.credit_card import CreditCard

        parts = data.split("_", 2)
        action = parts[1]
        card_id = parts[2] if len(parts) > 2 else None

        if action == "add" and parts[2] == "new":
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")]
            ]
            await query.edit_message_text(
                "💳 <b>Add New Card</b>\n\n"
                "Use /addcard to add a new card.\n"
                "Example: /addcard HDFC 1234 20000",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        elif action == "usage" and card_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    keyboard = [
                        [InlineKeyboardButton("🔙 Back", callback_data="menu_cards")]
                    ]
                    await query.edit_message_text(
                        f"📊 <b>Card Usage</b>\n\n"
                        f"Use /cardusage to view detailed usage for this card.",
                        parse_mode="HTML",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                    )
        elif action == "edit" and card_id:
            # Show card edit options
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.credit_card import CreditCard

                    card = session.get(CreditCard, uuid.UUID(card_id))

                    if card and card.user_id == db_user.id:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🏷️ Edit Name",
                                    callback_data=f"card_editfield_name_{card_id}",
                                )
                            ],
                            [
                                InlineKeyboardButton(
                                    "💰 Edit Limit",
                                    callback_data=f"card_editfield_limit_{card_id}",
                                )
                            ],
                            [
                                InlineKeyboardButton(
                                    "📅 Edit Billing Day",
                                    callback_data=f"card_editfield_billing_{card_id}",
                                )
                            ],
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_cards"
                                )
                            ],
                        ]

                        await query.edit_message_text(
                            f"✏️ <b>Edit Card: {card.card_name}</b>\n\n"
                            f"Card: ****{card.last_4_digits}\n"
                            f"Limit: ₹{card.monthly_limit:,.0f if card.monthly_limit else 0}\n"
                            f"Billing Day: {card.billing_day if card.billing_day else 'Not set'}\n\n"
                            f"What would you like to edit?",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                            parse_mode="HTML",
                        )
        elif action == "editfield" and card_id:
            # Handle field editing
            parts = data.split("_")
            field = parts[2] if len(parts) > 2 else None
            card_id = parts[3] if len(parts) > 3 else None

            if field and card_id:
                context.user_data["editing_card_id"] = card_id
                context.user_data["editing_card_field"] = field

                if field == "name":
                    await query.edit_message_text(
                        "🏷️ <b>Edit Card Name</b>\n\n" "Send the new card name:",
                        parse_mode="HTML",
                    )
                    context.user_data["awaiting_card_name"] = True
                elif field == "limit":
                    await query.edit_message_text(
                        "💰 <b>Edit Monthly Limit</b>\n\n"
                        "Send the new monthly limit (number only):",
                        parse_mode="HTML",
                    )
                    context.user_data["awaiting_card_limit"] = True
                elif field == "billing":
                    await query.edit_message_text(
                        "📅 <b>Edit Billing Day</b>\n\n" "Send the billing day (1-31):",
                        parse_mode="HTML",
                    )
                    context.user_data["awaiting_card_billing"] = True
        elif action == "delete" and card_id:
            # Confirm card deletion
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.credit_card import CreditCard

                    card = session.get(CreditCard, uuid.UUID(card_id))

                    if card and card.user_id == db_user.id:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "✅ Yes, Delete",
                                    callback_data=f"card_confirmdelete_{card_id}",
                                )
                            ],
                            [
                                InlineKeyboardButton(
                                    "❌ Cancel", callback_data="menu_cards"
                                )
                            ],
                        ]

                        await query.edit_message_text(
                            f"🗑️ <b>Delete Card?</b>\n\n"
                            f"Are you sure you want to delete <b>{card.card_name}</b> (****{card.last_4_digits})?\n\n"
                            f"⚠️ This will mark the card as inactive, but transaction history will be preserved.",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                            parse_mode="HTML",
                        )
        elif action == "confirmdelete" and card_id:
            # Actually delete (deactivate) the card
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.credit_card import CreditCard

                    card = session.get(CreditCard, uuid.UUID(card_id))

                    if card and card.user_id == db_user.id:
                        card_name = card.card_name
                        card.is_active = False
                        card.updated_at = datetime.utcnow()
                        session.add(card)
                        session.commit()

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_cards"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"✅ <b>{card_name}</b> has been deactivated.\n\n"
                            f"Transaction history has been preserved.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )

    elif data.startswith("friend_"):
        # Friend action handlers
        from app.models.friend import Friend

        parts = data.split("_", 2)
        action = parts[1]
        friend_id = parts[2] if len(parts) > 2 else None

        if action == "add" and parts[2] == "new":
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")]
            ]
            await query.edit_message_text(
                "👥 <b>Add New Friend</b>\n\n"
                "Use /addfriend &lt;name&gt; to add a friend.\n"
                "Example: /addfriend John",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        elif action == "lend" and friend_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()
                    if friend:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"💸 <b>Lend Money to {friend.friend_name}</b>\n\n"
                            f"Use /lend &lt;amount&gt; {friend.friend_name} &lt;reason&gt;\n"
                            f"Example: /lend 500 {friend.friend_name} Lunch",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "borrow" and friend_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()
                    if friend:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"💰 <b>Borrow Money from {friend.friend_name}</b>\n\n"
                            f"Use /borrow &lt;amount&gt; {friend.friend_name} &lt;reason&gt;\n"
                            f"Example: /borrow 500 {friend.friend_name} Dinner",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "settle" and friend_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()
                    if friend:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"✅ <b>Settle with {friend.friend_name}</b>\n\n"
                            f"Use /settle {friend.friend_name} to record settlement.\n"
                            f"Example: /settle {friend.friend_name}",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "history" and friend_id:
            # Show friend transaction history
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.friend import PeerTransaction

                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()

                    if friend:
                        # Get all peer transactions with this friend
                        transactions = session.exec(
                            select(PeerTransaction)
                            .where(
                                PeerTransaction.user_id == db_user.id,
                                PeerTransaction.friend_id == friend.id,
                            )
                            .order_by(PeerTransaction.transaction_date.desc())
                        ).all()

                        if transactions:
                            text = f"📜 <b>Transaction History with {friend.friend_name}</b>\n\n"

                            for txn in transactions[:15]:  # Show last 15
                                status_emoji = {
                                    "pending": "⏳",
                                    "partial": "🔶",
                                    "settled": "✅",
                                }.get(txn.status, "❓")

                                type_emoji = (
                                    "📈" if txn.transaction_type == "lend" else "📉"
                                )
                                type_text = (
                                    "You lent"
                                    if txn.transaction_type == "lend"
                                    else "You borrowed"
                                )

                                text += f"{status_emoji} {type_emoji} {type_text} ₹{txn.amount}\n"
                                text += (
                                    f"   {txn.transaction_date.strftime('%d %b %Y')}\n"
                                )
                                if txn.description:
                                    text += f"   {txn.description}\n"
                                text += "\n"
                        else:
                            text = f"📜 <b>Transaction History with {friend.friend_name}</b>\n\n"
                            text += "No transactions yet."

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]

                        await query.edit_message_text(
                            text,
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "remove" and friend_id:
            # Confirm friend removal
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(
                            Friend.id == uuid.UUID(friend_id),
                            Friend.user_id == db_user.id,
                        )
                    ).first()

                    if friend:
                        # Check if there are unsettled transactions
                        from app.models.friend import PeerTransaction

                        unsettled = session.exec(
                            select(PeerTransaction).where(
                                PeerTransaction.user_id == db_user.id,
                                PeerTransaction.friend_id == friend.id,
                                PeerTransaction.status != "settled",
                            )
                        ).all()

                        warning = ""
                        if unsettled:
                            warning = f"\n\n⚠️ <b>Warning:</b> There are {len(unsettled)} unsettled transaction(s) with this friend."

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "✅ Yes, Remove",
                                    callback_data=f"friend_confirmremove_{friend_id}",
                                )
                            ],
                            [
                                InlineKeyboardButton(
                                    "❌ Cancel", callback_data="menu_friends"
                                )
                            ],
                        ]

                        await query.edit_message_text(
                            f"🗑️ <b>Remove {friend.friend_name}?</b>\n\n"
                            f"This will permanently remove this friend from your list.{warning}",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                            parse_mode="HTML",
                        )
        elif action == "confirmremove" and friend_id:
            # Actually remove the friend
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(
                            Friend.id == uuid.UUID(friend_id),
                            Friend.user_id == db_user.id,
                        )
                    ).first()

                    if friend:
                        friend_name = friend.friend_name
                        session.delete(friend)
                        session.commit()

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"✅ <b>{friend_name}</b> has been removed from your friends list.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )

    elif data.startswith("balance_"):
        # Balance action handlers
        from app.models.friend import Friend

        parts = data.split("_", 2)
        action = parts[1]
        friend_id = parts[2] if len(parts) > 2 else None

        if action == "settle" and friend_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()
                    if friend:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"✅ <b>Settle Full Balance</b>\n\n"
                            f"Use /settle {friend.friend_name} to record full settlement.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "partial" and friend_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()
                    if friend:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"💵 <b>Partial Settlement</b>\n\n"
                            f"Use /settle {friend.friend_name} &lt;amount&gt; for partial payment.\n"
                            f"Example: /settle {friend.friend_name} 200",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "remind" and friend_id:
            # Send reminder about pending payment
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.friend import PeerTransaction

                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()

                    if friend:
                        # Calculate pending amount
                        from sqlalchemy import func

                        lent = session.exec(
                            select(func.sum(PeerTransaction.amount)).where(
                                PeerTransaction.user_id == db_user.id,
                                PeerTransaction.friend_id == friend.id,
                                PeerTransaction.transaction_type == "lend",
                                PeerTransaction.status != "settled",
                            )
                        ).one() or Decimal(0)

                        borrowed = session.exec(
                            select(func.sum(PeerTransaction.amount)).where(
                                PeerTransaction.user_id == db_user.id,
                                PeerTransaction.friend_id == friend.id,
                                PeerTransaction.transaction_type == "borrow",
                                PeerTransaction.status != "settled",
                            )
                        ).one() or Decimal(0)

                        balance = lent - borrowed

                        if balance > 0:
                            reminder_text = (
                                f"🔔 <b>Payment Reminder</b>\n\n"
                                f"Reminder sent to {friend.friend_name}!\n\n"
                                f"Outstanding amount: ₹{balance}\n\n"
                            )

                            if friend.friend_phone:
                                reminder_text += (
                                    f"You can contact them at: {friend.friend_phone}\n"
                                )
                            if friend.friend_upi:
                                reminder_text += f"UPI ID: {friend.friend_upi}\n"

                            reminder_text += "\n💬 You can manually send them a message with the pending amount."
                        else:
                            reminder_text = (
                                f"ℹ️ No pending payment from {friend.friend_name}."
                            )

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]

                        await query.edit_message_text(
                            reminder_text,
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "mark" and friend_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()
                    if friend:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"✅ <b>Mark as Settled</b>\n\n"
                            f"Use /markassettled {friend.friend_name} to mark transactions as settled.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "history" and friend_id:
            # Show balance history for this friend
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.friend import PeerTransaction

                    friend = session.exec(
                        select(Friend).where(Friend.id == uuid.UUID(friend_id))
                    ).first()

                    if friend:
                        # Get all transactions including settled ones
                        transactions = session.exec(
                            select(PeerTransaction)
                            .where(
                                PeerTransaction.user_id == db_user.id,
                                PeerTransaction.friend_id == friend.id,
                            )
                            .order_by(PeerTransaction.transaction_date.desc())
                        ).all()

                        if transactions:
                            text = f"📊 <b>Balance History with {friend.friend_name}</b>\n\n"

                            running_balance = Decimal(0)
                            for txn in reversed(
                                transactions[-10:]
                            ):  # Last 10 in chronological order
                                if txn.transaction_type == "lend":
                                    running_balance += txn.amount
                                    text += f"📈 +₹{txn.amount} (lent) - Balance: ₹{running_balance}\n"
                                else:
                                    running_balance -= txn.amount
                                    text += f"📉 -₹{txn.amount} (borrowed) - Balance: ₹{running_balance}\n"
                                text += f"   {txn.transaction_date.strftime('%d %b %Y')}\n\n"

                            if running_balance > 0:
                                text += f"\n💵 Current: <b>{friend.friend_name} owes you ₹{running_balance}</b>"
                            elif running_balance < 0:
                                text += f"\n💵 Current: <b>You owe {friend.friend_name} ₹{abs(running_balance)}</b>"
                            else:
                                text += f"\n✅ <b>All settled!</b>"
                        else:
                            text = f"📊 <b>Balance History with {friend.friend_name}</b>\n\n"
                            text += "No transactions yet."

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back", callback_data="menu_friends"
                                )
                            ]
                        ]

                        await query.edit_message_text(
                            text,
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )

    elif data.startswith("recurring_") or data == "menu_subscriptions":
        # Subscription management handlers
        if data == "menu_subscriptions":
            data = "menu_recurring"  # Normalize to internal naming

        from app.models.recurring_payment import RecurringPayment

        parts = data.split("_", 2)
        action = parts[1]
        recurring_id = parts[2] if len(parts) > 2 else None

        if action == "add" and parts[2] == "new":
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Menu", callback_data="back_to_menu")]
            ]
            await query.edit_message_text(
                "🔄 <b>Add Subscription</b>\n\n"
                "Use /addrecurring to add a new subscription.\n"
                "This will start an interactive setup process.",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        elif action == "edit" and recurring_id:
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🔙 Back", callback_data=f"recurring_back_{recurring_id}"
                    )
                ]
            ]
            await query.edit_message_text(
                "✏️ <b>Edit Subscription</b>\n\n"
                "Subscription editing feature coming soon!",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        elif action == "pause" and recurring_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    sub = session.exec(
                        select(RecurringPayment).where(
                            RecurringPayment.id == uuid.UUID(recurring_id)
                        )
                    ).first()
                    if sub:
                        sub.status = "paused"
                        session.add(sub)
                        session.commit()
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back to Subscriptions",
                                    callback_data="menu_recurring",
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"⏸️ <b>Subscription Paused</b>\n\n"
                            f"{sub.service_name} has been paused.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "resume" and recurring_id:
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    sub = session.exec(
                        select(RecurringPayment).where(
                            RecurringPayment.id == uuid.UUID(recurring_id)
                        )
                    ).first()
                    if sub:
                        sub.status = "active"
                        session.add(sub)
                        session.commit()
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back to Subscriptions",
                                    callback_data="menu_recurring",
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"▶️ <b>Subscription Resumed</b>\n\n"
                            f"{sub.service_name} has been resumed.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "changecard" and recurring_id:
            # Show card selection for changing payment method
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.credit_card import CreditCard
                    from app.telegram.keyboards import get_card_selection_keyboard

                    cards = session.exec(
                        select(CreditCard).where(
                            CreditCard.user_id == db_user.id,
                            CreditCard.is_active == True,
                        )
                    ).all()

                    # Store recurring_id in context to avoid callback_data length limit
                    context.user_data["changing_card_for_recurring"] = recurring_id

                    keyboard = get_card_selection_keyboard(cards, recurring_id)

                    await query.edit_message_text(
                        "💳 <b>Change Payment Method</b>\n\n" "Select a card:",
                        reply_markup=keyboard,
                        parse_mode="HTML",
                    )
        elif action == "setcard":
            # Update the card for subscription
            from app.models.credit_card import CreditCard

            # Get card_id from callback_data (format: recurring_setcard_{card_id} or recurring_setcard_none)
            parts = data.split("_")
            card_id = parts[2] if len(parts) > 2 else None

            # Get recurring_id from context
            recurring_id = context.user_data.get("changing_card_for_recurring")

            if recurring_id:
                user = update.effective_user
                with Session(engine) as session:
                    db_user = session.exec(
                        select(User).where(User.telegram_id == user.id)
                    ).first()
                    if db_user:
                        sub = session.exec(
                            select(RecurringPayment).where(
                                RecurringPayment.id == uuid.UUID(recurring_id),
                                RecurringPayment.user_id == db_user.id,
                            )
                        ).first()

                        if sub:
                            if card_id == "none":
                                # Set to no card (other payment method)
                                sub.credit_card_id = None
                                sub.updated_at = datetime.utcnow()
                                session.add(sub)
                                session.commit()

                                # Clear context
                                context.user_data.pop(
                                    "changing_card_for_recurring", None
                                )
                                keyboard = [
                                    [
                                        InlineKeyboardButton(
                                            "🔙 Back",
                                            callback_data=f"recurring_back_{recurring_id}",
                                        )
                                    ]
                                ]

                                await query.edit_message_text(
                                    f"✅ <b>Payment Method Updated</b>\n\n"
                                    f"{sub.service_name} set to other payment method (no card).",
                                    parse_mode="HTML",
                                    reply_markup=InlineKeyboardMarkup(keyboard),
                                )
                            elif card_id:
                                card = session.get(CreditCard, uuid.UUID(card_id))

                                if card:
                                    sub.credit_card_id = card.id
                                    sub.updated_at = datetime.utcnow()
                                    session.add(sub)
                                    session.commit()

                                    # Clear context
                                    context.user_data.pop(
                                        "changing_card_for_recurring", None
                                    )

                                    keyboard = [
                                        [
                                            InlineKeyboardButton(
                                                "🔙 Back",
                                                callback_data=f"recurring_back_{recurring_id}",
                                            )
                                        ]
                                    ]

                                    await query.edit_message_text(
                                        f"✅ <b>Card Updated</b>\n\n"
                                        f"{sub.service_name} payment method changed to:\n"
                                        f"💳 {card.card_name} (••{card.last_4_digits})",
                                        parse_mode="HTML",
                                        reply_markup=InlineKeyboardMarkup(keyboard),
                                    )
        elif action == "history" and recurring_id:
            # Show payment history
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    from app.models.recurring_payment import RecurringPaymentHistory

                    sub = session.exec(
                        select(RecurringPayment).where(
                            RecurringPayment.id == uuid.UUID(recurring_id),
                            RecurringPayment.user_id == db_user.id,
                        )
                    ).first()

                    if sub:
                        history_records = session.exec(
                            select(RecurringPaymentHistory)
                            .where(
                                RecurringPaymentHistory.recurring_payment_id == sub.id
                            )
                            .order_by(RecurringPaymentHistory.expected_date.desc())
                        ).all()

                        if history_records:
                            text = f"📜 <b>{sub.service_name} - Payment History</b>\n\n"
                            for record in history_records[:10]:  # Show last 10
                                status_emoji = {
                                    "charged": "✅",
                                    "pending": "⏳",
                                    "failed": "❌",
                                    "skipped": "⏭️",
                                }.get(record.status, "❓")

                                text += f"{status_emoji} {record.expected_date.strftime('%d %b %Y')} - "
                                if record.actual_amount:
                                    text += f"₹{record.actual_amount}\n"
                                else:
                                    text += f"₹{record.expected_amount} (expected)\n"
                        else:
                            text = f"📜 <b>{sub.service_name} - Payment History</b>\n\n"
                            text += "No payment history yet."

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back",
                                    callback_data=f"recurring_back_{recurring_id}",
                                )
                            ]
                        ]

                        await query.edit_message_text(
                            text,
                            reply_markup=InlineKeyboardMarkup(keyboard),
                            parse_mode="HTML",
                        )
        elif action == "delete" and recurring_id:
            # Confirm deletion
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    sub = session.exec(
                        select(RecurringPayment).where(
                            RecurringPayment.id == uuid.UUID(recurring_id),
                            RecurringPayment.user_id == db_user.id,
                        )
                    ).first()

                    if sub:
                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "✅ Yes, Delete",
                                    callback_data=f"recurring_confirmdelete_{recurring_id}",
                                )
                            ],
                            [
                                InlineKeyboardButton(
                                    "❌ Cancel",
                                    callback_data=f"recurring_back_{recurring_id}",
                                )
                            ],
                        ]

                        await query.edit_message_text(
                            f"⚠️ <b>Delete Subscription</b>\n\n"
                            f"Are you sure you want to delete <b>{sub.service_name}</b>?\n\n"
                            f"This will permanently remove the subscription and its history.",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                            parse_mode="HTML",
                        )
        elif action == "confirmdelete" and recurring_id:
            # Actually delete the subscription
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    sub = session.exec(
                        select(RecurringPayment).where(
                            RecurringPayment.id == uuid.UUID(recurring_id),
                            RecurringPayment.user_id == db_user.id,
                        )
                    ).first()

                    if sub:
                        service_name = sub.service_name
                        session.delete(sub)
                        session.commit()

                        keyboard = [
                            [
                                InlineKeyboardButton(
                                    "🔙 Back to Subscriptions",
                                    callback_data="menu_recurring",
                                )
                            ]
                        ]
                        await query.edit_message_text(
                            f"✅ <b>{service_name}</b> subscription has been deleted.",
                            parse_mode="HTML",
                            reply_markup=InlineKeyboardMarkup(keyboard),
                        )
        elif action == "back" and recurring_id:
            # Go back to subscription details
            user = update.effective_user
            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()
                if db_user:
                    sub = session.exec(
                        select(RecurringPayment).where(
                            RecurringPayment.id == uuid.UUID(recurring_id),
                            RecurringPayment.user_id == db_user.id,
                        )
                    ).first()

                    if sub:
                        from app.telegram.keyboards import (
                            get_recurring_management_keyboard,
                        )

                        status_emoji = "✅" if sub.status == "active" else "⏸️"
                        sub_text = f"{status_emoji} <b>{sub.service_name}</b>\n"
                        sub_text += f"   ₹{sub.amount:,.0f} / {sub.billing_frequency}\n"
                        sub_text += f"   Next billing: {sub.next_billing_date.strftime('%d %b %Y')}\n"

                        if sub.credit_card_id:
                            from app.models.credit_card import CreditCard

                            card = session.get(CreditCard, sub.credit_card_id)
                            if card:
                                sub_text += (
                                    f"   💳 {card.card_name} *{card.last_4_digits}\n"
                                )

                        keyboard = get_recurring_management_keyboard(
                            str(sub.id), sub.status == "active"
                        )

                        await query.edit_message_text(
                            sub_text, parse_mode="HTML", reply_markup=keyboard
                        )

    else:
        await query.edit_message_text("Unknown action")


def register_handlers(app: Application):
    """
    Register all bot handlers
    """
    # Command handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CommandHandler("add", add_transaction_command))
    app.add_handler(CommandHandler("addpast", addpast_command))
    app.add_handler(CommandHandler("transactions", transactions_command))
    app.add_handler(CommandHandler("categories", categories_command))
    app.add_handler(CommandHandler("cards", cards_command))
    app.add_handler(CommandHandler("addcard", addcard_command))
    app.add_handler(CommandHandler("friends", friends_command))
    app.add_handler(CommandHandler("addfriend", addfriend_command))
    app.add_handler(CommandHandler("balances", balances_command))
    app.add_handler(CommandHandler("borrow", borrow_command))
    app.add_handler(CommandHandler("lend", lend_command))
    app.add_handler(CommandHandler("recurring", recurring_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("export", export_command))
    app.add_handler(CommandHandler("settings", settings_command))

    # New feature commands
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(CommandHandler("trends", trends_command))
    app.add_handler(CommandHandler("setbudget", setbudget_command))
    app.add_handler(CommandHandler("budgetstatus", budgetstatus_command))
    app.add_handler(CommandHandler("cardusage", cardusage_command))

    # Conversation handlers (must be added before callback handlers)
    app.add_handler(split_conversation)
    app.add_handler(recurring_conversation)

    # New feature conversation handlers
    app.add_handler(loan_conv_handler)
    app.add_handler(loan_repay_conv_handler)
    app.add_handler(deleteloan_conv_handler)
    app.add_handler(emi_conv_handler)
    app.add_handler(emipay_conv_handler)
    app.add_handler(deleteemi_conv_handler)

    # New feature view commands
    app.add_handler(CommandHandler("loans", loans_command))
    app.add_handler(CommandHandler("emis", emis_command))
    app.add_handler(CommandHandler("wallets", wallets_command))

    # New feature commands
    app.add_handler(CommandHandler("transfer", transfer_command))
    app.add_handler(CommandHandler("addwallet", wallet_add_command))
    app.add_handler(CommandHandler("walletload", wallet_load_command))

    # Other split-related commands
    app.add_handler(CommandHandler("splits", splits_command))
    app.add_handler(CommandHandler("splitpast", splitpast_command))
    app.add_handler(CommandHandler("settle", settle_command))
    app.add_handler(CommandHandler("settlewith", settlewith_command))
    app.add_handler(CommandHandler("friendpaid", friendpaid_command))
    app.add_handler(CommandHandler("friendpaidpast", friendpaidpast_command))
    app.add_handler(CommandHandler("recordsettlement", recordsettlement_command))
    app.add_handler(CommandHandler("markassettled", markassettled_command))

    # Callback query handler (for inline buttons)
    app.add_handler(
        CallbackQueryHandler(
            handle_markassettled_confirmation, pattern="^markassettled_"
        )
    )
    app.add_handler(
        CallbackQueryHandler(handle_settlement_direction, pattern="^settle_direction_")
    )
    app.add_handler(
        CallbackQueryHandler(handle_split_method_selection, pattern="^split_method_")
    )
    app.add_handler(
        CallbackQueryHandler(handle_split_method_selection, pattern="^split_cancel$")
    )
    app.add_handler(CallbackQueryHandler(handle_quick_action, pattern="^quick_"))
    app.add_handler(CallbackQueryHandler(button_callback))

    # Message handlers for smart interactions (must be last)
    # Handle follow-up messages for quick actions
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_followup_message),
        group=1,
    )
    # Handle amount messages (e.g., "500", "500 for food")
    app.add_handler(
        MessageHandler(
            filters.Regex(r"^\d+(?:\.\d+)?(?:\s+.*)?$") & ~filters.COMMAND,
            handle_amount_message,
        ),
        group=0,
    )
