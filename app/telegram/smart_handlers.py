"""
Smart message handlers for natural interactions
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from decimal import Decimal
import re
from sqlmodel import Session, select
from app.database import engine
from app.models.user import User
from app.models.friend import Friend


async def get_friend_selection_keyboard(
    user_telegram_id: int, action_prefix: str, max_per_row: int = 2
):
    """
    Generate inline keyboard with friend buttons
    Returns tuple: (keyboard, friends_list)
    """
    with Session(engine) as session:
        db_user = session.exec(
            select(User).where(User.telegram_id == user_telegram_id)
        ).first()
        if not db_user:
            return None, []

        friends = session.exec(select(Friend).where(Friend.user_id == db_user.id)).all()

        if not friends:
            return None, []

        # Create buttons in rows
        keyboard = []
        row = []
        for friend in friends:
            row.append(
                InlineKeyboardButton(
                    friend.friend_name, callback_data=f"{action_prefix}:{friend.id}"
                )
            )
            if len(row) >= max_per_row:
                keyboard.append(row)
                row = []

        if row:  # Add remaining buttons
            keyboard.append(row)

        # Add cancel button
        keyboard.append(
            [InlineKeyboardButton("❌ Cancel", callback_data=f"{action_prefix}:cancel")]
        )

        return InlineKeyboardMarkup(keyboard), friends


async def handle_amount_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle messages that start with an amount
    Examples:
    - "500" -> Show action buttons
    - "500 for food" -> Show action buttons with description
    - "500 coffee" -> Show action buttons with description
    """
    message_text = update.message.text.strip()

    # Try to parse amount and optional description
    # Patterns: "500", "500 for food", "500 coffee"
    pattern = r"^(\d+(?:\.\d+)?)\s*(?:for\s+)?(.*)$"
    match = re.match(pattern, message_text, re.IGNORECASE)

    if not match:
        return  # Not an amount message

    try:
        amount = Decimal(match.group(1))
        description = match.group(2).strip() if match.group(2) else ""

        # Clear any previous awaiting states first to prevent stuck states
        keys_to_clear = [
            "awaiting_income_source",
            "awaiting_lend_friend",
            "awaiting_borrow_friend",
            "awaiting_friendpaid_friend",
            "awaiting_split_friends",
            "awaiting_settle_friend",
            "quick_lend_amount",
            "quick_lend_description",
            "quick_borrow_amount",
            "quick_borrow_description",
            "quick_friendpaid_amount",
            "quick_friendpaid_description",
            "quick_settle_amount",
            "quick_settle_description",
            "quick_settle_direction",
            "split_quick_data",
        ]
        for key in keys_to_clear:
            context.user_data.pop(key, None)

        # Store in context for later use
        context.user_data["quick_amount"] = amount
        context.user_data["quick_description"] = description

        # Create action buttons
        desc_text = f" for <b>{description}</b>" if description else ""

        keyboard = [
            [
                InlineKeyboardButton("💸 Add Expense", callback_data="quick_expense"),
                InlineKeyboardButton("💰 Add Income", callback_data="quick_income"),
            ],
            [
                InlineKeyboardButton("🍕 Split Bill", callback_data="quick_split"),
            ],
            [
                InlineKeyboardButton("📤 I Lent", callback_data="quick_lend"),
                InlineKeyboardButton("📥 I Borrowed", callback_data="quick_borrow"),
            ],
            [
                InlineKeyboardButton(
                    "👤 Friend Paid for Me", callback_data="quick_friendpaid"
                ),
            ],
            [
                InlineKeyboardButton(
                    "✅ Settle with Friend", callback_data="quick_settle"
                ),
            ],
            [
                InlineKeyboardButton("❌ Cancel", callback_data="quick_cancel"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"💰 Amount: ₹{amount}{desc_text}\n\n"
            "What do you want to do with this amount?",
            parse_mode="HTML",
            reply_markup=reply_markup,
        )

    except (ValueError, Exception):
        # Not a valid amount, ignore
        return


async def handle_quick_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle quick action button clicks"""
    query = update.callback_query
    await query.answer()

    action = query.data.replace("quick_", "")

    if action == "cancel":
        context.user_data.pop("quick_amount", None)
        context.user_data.pop("quick_description", None)
        await query.edit_message_text("❌ Cancelled.")
        return

    amount = context.user_data.get("quick_amount")
    description = context.user_data.get("quick_description", "")

    if not amount:
        await query.edit_message_text("❌ Amount not found. Please try again.")
        return

    user = update.effective_user

    if action == "expense":
        # Add expense - ask for category if no description
        from app.telegram.keyboards import get_category_keyboard
        from app.models.user import User
        from app.models.transaction import TransactionCategory
        from sqlmodel import Session, select
        from app.database import engine

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                # Store transaction data
                context.user_data["pending_transaction"] = {
                    "amount": amount,
                    "merchant": description or "Quick expense",
                    "transaction_date": __import__("datetime").datetime.utcnow(),
                }

                keyboard = get_category_keyboard()

                desc_text = f"\nMerchant: {description}" if description else ""

                await query.edit_message_text(
                    f"💸 <b>Add Expense</b>\n"
                    f"Amount: ₹{amount}{desc_text}\n\n"
                    "Select a category:",
                    parse_mode="HTML",
                    reply_markup=keyboard,
                )
            else:
                await query.edit_message_text(
                    "❌ User not found. Please use /start first."
                )

    elif action == "income":
        # Add income - ask for source if no description
        if not description:
            await query.edit_message_text(
                f"💰 <b>Add Income</b>\n"
                f"Amount: ₹{amount}\n\n"
                "What's the source of this income?\n"
                "Example: Salary, Freelance, Gift"
            )
            context.user_data["awaiting_income_source"] = True
        else:
            # Create income transaction directly
            from app.models.user import User
            from app.models.transaction import Transaction
            from app.services.transaction_service import TransactionService
            from sqlmodel import Session, select
            from app.database import engine

            with Session(engine) as session:
                db_user = session.exec(
                    select(User).where(User.telegram_id == user.id)
                ).first()

                if db_user:
                    transaction = TransactionService.create_transaction(
                        session=session,
                        user_id=db_user.id,
                        amount=amount,
                        merchant=description,
                        transaction_type="credit",
                        transaction_date=__import__("datetime").datetime.utcnow(),
                        source="manual",
                    )

                    await query.edit_message_text(
                        f"✅ <b>Income Added!</b>\n\n"
                        f"💰 Amount: ₹{amount}\n"
                        f"📝 Source: {description}",
                        parse_mode="HTML",
                    )
                else:
                    await query.edit_message_text("❌ User not found.")

    elif action == "split":
        # Start split flow with pre-filled amount
        context.user_data["split_prefill"] = {
            "amount": amount,
            "description": description,
        }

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

        await query.edit_message_text(
            f"🍕 <b>Split Bill</b>\n"
            f"Amount: ₹{amount}\n\n"
            "How do you want to split this?",
            reply_markup=reply_markup,
        )

        # Trigger split flow
        from app.telegram.conversations import split_method

        # Store state for conversation to pick up
        context.user_data["db_user_id"] = str(user.id)
        context.user_data["split_data"] = {"amount": amount, "description": description}

    elif action == "lend":
        # Start lend flow - ask for friend name
        context.user_data["quick_lend_amount"] = amount
        context.user_data["quick_lend_description"] = description

        await query.edit_message_text(
            f"📤 <b>Record Lent Money</b>\n"
            f"Amount: ₹{amount}\n\n"
            "Who did you lend to?\n"
            "Example: John"
        )
        context.user_data["awaiting_lend_friend"] = True

    elif action == "borrow":
        # Start borrow flow - ask for friend name
        context.user_data["quick_borrow_amount"] = amount
        context.user_data["quick_borrow_description"] = description

        await query.edit_message_text(
            f"📥 <b>Record Borrowed Money</b>\n"
            f"Amount: ₹{amount}\n\n"
            "Who did you borrow from?\n"
            "Example: John"
        )
        context.user_data["awaiting_borrow_friend"] = True

    elif action == "friendpaid":
        # Start friend paid flow - ask for friend name
        context.user_data["quick_friendpaid_amount"] = amount
        context.user_data["quick_friendpaid_description"] = description

        await query.edit_message_text(
            f"👤 <b>Friend Paid for Me</b>\n"
            f"Amount: ₹{amount}\n\n"
            "Which friend paid?\n"
            "Example: John",
            parse_mode="HTML",
        )
        context.user_data["awaiting_friendpaid_friend"] = True

    elif action == "settle":
        # Start settlement flow - ask who settled
        context.user_data["quick_settle_amount"] = amount
        context.user_data["quick_settle_description"] = description

        keyboard = [
            [
                InlineKeyboardButton(
                    "💸 I Settled (I paid)", callback_data="settle_direction_i_paid"
                ),
            ],
            [
                InlineKeyboardButton(
                    "💰 They Settled (They paid me)",
                    callback_data="settle_direction_they_paid",
                ),
            ],
            [
                InlineKeyboardButton("❌ Cancel", callback_data="quick_cancel"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            f"✅ <b>Settle Balance</b>\n"
            f"Amount: ₹{amount}\n\n"
            "Who made the settlement payment?",
            parse_mode="HTML",
            reply_markup=reply_markup,
        )

    # Clear quick action data
    context.user_data.pop("quick_amount", None)
    context.user_data.pop("quick_description", None)


async def handle_split_method_selection(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    """Handle split method selection (equal/custom) from quick action"""
    query = update.callback_query
    await query.answer()

    method = query.data.replace("split_method_", "")

    if method in ["cancel", "split_cancel"]:
        await query.edit_message_text("❌ Split cancelled.")
        context.user_data.clear()
        return

    # Get stored data
    split_data = context.user_data.get("split_prefill", {})
    amount = split_data.get("amount")
    description = split_data.get("description", "")

    if not amount:
        await query.edit_message_text("❌ Amount not found. Please try again.")
        return

    user = update.effective_user

    # Get user's friends
    from app.models.user import User
    from app.models.friend import Friend
    from sqlmodel import Session, select
    from app.database import engine

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await query.edit_message_text("❌ User not found. Please use /start first.")
            return

        friends = session.exec(select(Friend).where(Friend.user_id == db_user.id)).all()

        if not friends:
            await query.edit_message_text(
                "❌ No friends found. Use /addfriend to add friends first."
            )
            return

        # Store split data
        context.user_data["split_quick_data"] = {
            "amount": amount,
            "description": description,
            "method": method,
            "user_id": db_user.id,
        }

        # Ask for friend names
        friend_names = [f.friend_name for f in friends]
        await query.edit_message_text(
            f"🍕 <b>Split Bill - {method.title()} Split</b>\n"
            f"Amount: ₹{amount}\n\n"
            f"Enter friend names separated by spaces:\n"
            f"Example: John Alice\n\n"
            f"Available friends: {', '.join(friend_names)}",
            parse_mode="HTML",
        )
        context.user_data["awaiting_split_friends"] = True


async def handle_split_method_selection(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    """Handle split method selection (equal/custom) from quick action"""
    query = update.callback_query
    await query.answer()

    method = query.data.replace("split_method_", "")

    if method == "cancel":
        await query.edit_message_text("❌ Split cancelled.")
        context.user_data.clear()
        return

    # Get stored data
    split_data = context.user_data.get("split_prefill", {})
    amount = split_data.get("amount")
    description = split_data.get("description", "")

    if not amount:
        await query.edit_message_text("❌ Amount not found. Please try again.")
        return

    user = update.effective_user

    # Get user's friends
    from app.models.user import User
    from app.models.friend import Friend
    from sqlmodel import Session, select
    from app.database import engine

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await query.edit_message_text("❌ User not found. Please use /start first.")
            return

        friends = session.exec(select(Friend).where(Friend.user_id == db_user.id)).all()

        if not friends:
            await query.edit_message_text(
                "❌ No friends found. Use /addfriend to add friends first."
            )
            return

        # Store split data
        context.user_data["split_quick_data"] = {
            "amount": amount,
            "description": description,
            "method": method,
            "user_id": db_user.id,
        }

        if method == "custom":
            # For custom split, skip friend selection and go directly to amounts
            # Create the split first
            from app.models.split import ExpenseSplit, SplitParticipant
            import uuid
            from datetime import datetime

            split = ExpenseSplit(
                id=uuid.uuid4(),
                user_id=db_user.id,
                total_amount=amount,
                description=description or "Split expense",
                split_method="unequal",
                paid_by_user=True,
                status="active",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            session.add(split)
            session.commit()

            # Show all friends and ask for custom amounts
            friend_examples = " ".join(
                [
                    f"{f.friend_name}:{int(amount / (len(friends) + 1))}"
                    for f in friends[:3]
                ]  # Show first 3
            )
            friend_list = ", ".join([f.friend_name for f in friends])

            await query.edit_message_text(
                f"📊 <b>Custom Split</b>\n"
                f"💰 Total: ₹{amount}\n"
                f"👥 Available friends: {friend_list}\n\n"
                f"<b>Enter how much each person owes:</b>\n"
                f"Format: <code>me:amount friend1:amount friend2:amount</code>\n\n"
                f"Example: <code>me:100 {friend_examples}</code>\n\n"
                f"⚠️ Amounts must add up to ₹{amount}\n"
                f"💡 Only include friends participating in this split",
                parse_mode="HTML",
            )
            context.user_data["awaiting_custom_amounts"] = True
            context.user_data["split_friends_list"] = friends  # Store all friends
            context.user_data["split_id"] = str(split.id)
            return

        # For equal split, ask for friend names
        friend_names = [f.friend_name for f in friends]
        await query.edit_message_text(
            f"🍕 <b>Split Bill - Equal Split</b>\n"
            f"Amount: ₹{amount}\n\n"
            f"Enter friend names separated by spaces:\n"
            f"Example: John Alice\n\n"
            f"Available friends: {', '.join(friend_names)}",
            parse_mode="HTML",
        )
        context.user_data["awaiting_split_friends"] = True


async def handle_settlement_direction(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    """Handle settlement direction selection (I paid / They paid)"""
    query = update.callback_query
    await query.answer()

    direction = query.data.replace("settle_direction_", "")

    if direction == "cancel":
        await query.edit_message_text("❌ Settlement cancelled.")
        context.user_data.clear()
        return

    # Store direction
    context.user_data["settle_direction"] = direction

    # Ask for friend name
    await query.edit_message_text(
        f"✅ <b>Settle Balance</b>\n"
        f"Amount: ₹{context.user_data.get('quick_settle_amount')}\n"
        f"Direction: {'I paid them' if direction == 'i_paid' else 'They paid me'}\n\n"
        "Which friend?\n"
        "Example: John",
        parse_mode="HTML",
    )
    context.user_data["awaiting_settle_friend"] = True


async def handle_followup_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle follow-up messages for quick actions"""
    message_text = update.message.text.strip()
    user = update.effective_user

    # Skip if this is a reply to a specific message (not a follow-up to our flow)
    if update.message.reply_to_message:
        return

    # Check if user wants to cancel
    if message_text.lower() in ["/cancel", "cancel"]:
        # Clear all awaiting states
        keys_to_clear = [
            "awaiting_income_source",
            "awaiting_lend_friend",
            "awaiting_borrow_friend",
            "awaiting_friendpaid_friend",
            "awaiting_split_friends",
            "awaiting_settle_friend",
            "quick_amount",
            "quick_description",
            "quick_lend_amount",
            "quick_lend_description",
            "quick_borrow_amount",
            "quick_borrow_description",
            "quick_friendpaid_amount",
            "quick_friendpaid_description",
            "quick_settle_amount",
            "quick_settle_description",
            "quick_settle_direction",
            "split_quick_data",
        ]
        for key in keys_to_clear:
            context.user_data.pop(key, None)

        await update.message.reply_text(
            "❌ <b>Cancelled</b>\n\n"
            "Send an amount to start again, or use /help to see all commands.",
            parse_mode="HTML",
        )
        return

    # Check which flow we're in
    if context.user_data.get("awaiting_custom_amounts"):
        # Handle custom split amounts
        from app.models.user import User
        from app.models.friend import Friend
        from app.models.split import ExpenseSplit, SplitParticipant
        from sqlmodel import Session, select
        from app.database import engine
        from decimal import Decimal
        import uuid

        split_data = context.user_data.get("split_quick_data", {})
        friends_list = context.user_data.get("split_friends_list", [])
        split_id_str = context.user_data.get("split_id")
        amount = split_data.get("amount")
        description = split_data.get("description", "Split expense")
        user_id = split_data.get("user_id")

        # Convert split_id to UUID
        try:
            split_id = (
                uuid.UUID(split_id_str)
                if isinstance(split_id_str, str)
                else split_id_str
            )
        except (ValueError, TypeError):
            await update.message.reply_text(
                "❌ Invalid split ID. Please start over with a new amount."
            )
            return

        # Parse custom amounts: "me:100 sankar:150 mukesh:50"
        try:
            amounts = {}
            parts = message_text.replace(",", " ").split()

            for part in parts:
                if ":" in part:
                    name, amt_str = part.split(":", 1)
                    name = name.strip().lower()
                    amounts[name] = Decimal(amt_str.strip())

            if not amounts:
                await update.message.reply_text(
                    "❌ Invalid format. Use: me:100 friend1:150 friend2:50"
                )
                return

            # Check if 'me' is included
            if "me" not in amounts and "i" not in amounts:
                await update.message.reply_text("❌ Please include your amount: me:100")
                return

            my_amount = amounts.get("me", amounts.get("i", Decimal(0)))

            # Validate total
            total_entered = sum(amounts.values())
            if total_entered != amount:
                await update.message.reply_text(
                    f"❌ Total amounts (₹{total_entered}) doesn't match split amount (₹{amount})\n\n"
                    f"Please enter amounts that add up to ₹{amount}"
                )
                return

            with Session(engine) as session:
                split = session.get(ExpenseSplit, split_id)
                db_user = session.exec(select(User).where(User.id == user_id)).first()

                if not split or not db_user:
                    await update.message.reply_text(
                        "❌ Split not found. Please try again."
                    )
                    return

                # Create user participant
                user_participant = SplitParticipant(
                    expense_split_id=split.id,
                    participant_type="self",
                    participant_id=db_user.id,
                    participant_name=db_user.first_name or "You",
                    share_amount=my_amount,
                    paid_amount=amount,  # User paid the full amount
                    status="pending",
                )
                session.add(user_participant)

                # Create friend participants
                friends_added = []
                for friend in friends_list:
                    friend_amount = amounts.get(friend.friend_name.lower(), Decimal(0))
                    if friend_amount > 0:
                        friend_participant = SplitParticipant(
                            expense_split_id=split.id,
                            participant_type="friend",
                            participant_id=friend.id,
                            participant_name=friend.friend_name,
                            share_amount=friend_amount,
                            paid_amount=Decimal(0),
                            status="pending",
                        )
                        session.add(friend_participant)
                        friends_added.append(f"{friend.friend_name}: ₹{friend_amount}")

                session.commit()

                you_get_back = amount - my_amount

                await update.message.reply_text(
                    f"✅ <b>Custom Split Created!</b>\n\n"
                    f"💰 Total: ₹{amount}\n"
                    f"📝 {description}\n"
                    f"👥 Participants:\n"
                    f"   • You: ₹{my_amount}\n"
                    + "\n".join([f"   • {fa}" for fa in friends_added])
                    + "\n\n"
                    f"💳 You paid: ₹{amount}\n"
                    f"📊 You get back: ₹{you_get_back:.2f}",
                    parse_mode="HTML",
                )

        except (ValueError, IndexError) as e:
            await update.message.reply_text(
                f"❌ Invalid format. Use: me:100 friend1:150 friend2:50\n\n"
                f"Make sure amounts are numbers and total equals ₹{amount}"
            )
            return

        # Clear custom amounts state
        context.user_data.pop("awaiting_custom_amounts", None)
        context.user_data.pop("split_friends_list", None)
        context.user_data.pop("split_id", None)
        context.user_data.pop("split_quick_data", None)
        context.user_data.pop("quick_amount", None)
        context.user_data.pop("quick_description", None)

    elif context.user_data.get("awaiting_income_source"):
        # Complete income transaction
        from app.models.user import User
        from app.services.transaction_service import TransactionService
        from sqlmodel import Session, select
        from app.database import engine

        amount = context.user_data.get("quick_amount")

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                transaction = TransactionService.create_transaction(
                    session=session,
                    user_id=db_user.id,
                    amount=amount,
                    merchant=message_text,
                    transaction_type="credit",
                    transaction_date=__import__("datetime").datetime.utcnow(),
                    source="manual",
                )

                await update.message.reply_text(
                    f"✅ <b>Income Added!</b>\n\n"
                    f"💰 Amount: ₹{amount}\n"
                    f"📝 Source: {message_text}",
                    parse_mode="HTML",
                )

        context.user_data.pop("awaiting_income_source", None)
        context.user_data.pop("quick_amount", None)

    elif context.user_data.get("awaiting_lend_friend"):
        # Complete lend transaction
        from app.models.user import User
        from app.models.friend import Friend, PeerTransaction
        from sqlmodel import Session, select
        from app.database import engine
        import uuid
        from datetime import datetime

        amount = context.user_data.get("quick_lend_amount")
        description = context.user_data.get("quick_lend_description", "Lent money")
        friend_name = message_text

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                friend = session.exec(
                    select(Friend).where(
                        Friend.user_id == db_user.id,
                        Friend.friend_name.ilike(f"%{friend_name}%"),
                    )
                ).first()

                if friend:
                    transaction = PeerTransaction(
                        id=uuid.uuid4(),
                        user_id=db_user.id,
                        friend_id=friend.id,
                        transaction_type="lend",
                        amount=amount,
                        description=description or "Lent money",
                        transaction_date=datetime.utcnow(),
                        status="pending",
                        created_at=datetime.utcnow(),
                        updated_at=datetime.utcnow(),
                    )
                    session.add(transaction)
                    session.commit()

                    await update.message.reply_text(
                        f"✅ <b>Recorded!</b>\n\n"
                        f"📤 You lent ₹{amount} to {friend.friend_name}\n"
                        f"📝 {description or 'Lent money'}\n\n"
                        f"They now owe you ₹{amount}.",
                        parse_mode="HTML",
                    )
                else:
                    await update.message.reply_text(
                        f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
                    )

        context.user_data.pop("awaiting_lend_friend", None)
        context.user_data.pop("quick_lend_amount", None)
        context.user_data.pop("quick_lend_description", None)

    elif context.user_data.get("awaiting_borrow_friend"):
        # Complete borrow transaction
        from app.models.user import User
        from app.models.friend import Friend, PeerTransaction
        from sqlmodel import Session, select
        from app.database import engine
        import uuid
        from datetime import datetime

        amount = context.user_data.get("quick_borrow_amount")
        description = context.user_data.get(
            "quick_borrow_description", "Borrowed money"
        )
        friend_name = message_text

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                friend = session.exec(
                    select(Friend).where(
                        Friend.user_id == db_user.id,
                        Friend.friend_name.ilike(f"%{friend_name}%"),
                    )
                ).first()

                if friend:
                    transaction = PeerTransaction(
                        id=uuid.uuid4(),
                        user_id=db_user.id,
                        friend_id=friend.id,
                        transaction_type="borrow",
                        amount=amount,
                        description=description or "Borrowed money",
                        transaction_date=datetime.utcnow(),
                        status="pending",
                        created_at=datetime.utcnow(),
                        updated_at=datetime.utcnow(),
                    )
                    session.add(transaction)
                    session.commit()

                    await update.message.reply_text(
                        f"✅ <b>Recorded!</b>\n\n"
                        f"📥 You borrowed ₹{amount} from {friend.friend_name}\n"
                        f"📝 {description or 'Borrowed money'}\n\n"
                        f"You now owe them ₹{amount}.",
                        parse_mode="HTML",
                    )
                else:
                    await update.message.reply_text(
                        f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
                    )

        context.user_data.pop("awaiting_borrow_friend", None)
        context.user_data.pop("quick_borrow_amount", None)
        context.user_data.pop("quick_borrow_description", None)

    elif context.user_data.get("awaiting_friendpaid_friend"):
        # Complete friend paid transaction
        from app.models.user import User
        from app.models.friend import Friend
        from app.models.split import ExpenseSplit, SplitParticipant
        from sqlmodel import Session, select
        from app.database import engine
        from decimal import Decimal

        amount = context.user_data.get("quick_friendpaid_amount")
        description = context.user_data.get("quick_friendpaid_description", "")
        friend_name = message_text

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                friend = session.exec(
                    select(Friend).where(
                        Friend.user_id == db_user.id,
                        Friend.friend_name.ilike(f"%{friend_name}%"),
                    )
                ).first()

                if friend:
                    # Create split where friend paid
                    split = ExpenseSplit(
                        user_id=db_user.id,
                        total_amount=amount,
                        description=f"{description or 'Expense'} (paid by {friend.friend_name})",
                        split_method="unequal",
                        paid_by_user=False,
                    )
                    session.add(split)
                    session.flush()

                    # User owes the full amount
                    user_participant = SplitParticipant(
                        expense_split_id=split.id,
                        participant_type="self",
                        participant_id=db_user.id,
                        participant_name=db_user.first_name or "You",
                        share_amount=amount,
                        paid_amount=Decimal(0),
                        status="pending",
                    )
                    session.add(user_participant)

                    # Friend paid
                    friend_participant = SplitParticipant(
                        expense_split_id=split.id,
                        participant_type="friend",
                        participant_id=friend.id,
                        participant_name=friend.friend_name,
                        share_amount=Decimal(0),
                        paid_amount=amount,
                        status="pending",
                    )
                    session.add(friend_participant)
                    session.commit()

                    await update.message.reply_text(
                        f"✅ <b>Recorded!</b>\n\n"
                        f"👤 {friend.friend_name} paid ₹{amount}\n"
                        f"📝 {description or 'Expense'}\n"
                        f"💳 You owe: ₹{amount}",
                        parse_mode="HTML",
                    )
                else:
                    await update.message.reply_text(
                        f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
                    )

        context.user_data.pop("awaiting_friendpaid_friend", None)
        context.user_data.pop("quick_friendpaid_amount", None)
        context.user_data.pop("quick_friendpaid_description", None)

    elif context.user_data.get("awaiting_split_friends"):
        # Complete split transaction
        from app.models.user import User
        from app.models.friend import Friend
        from app.models.split import ExpenseSplit, SplitParticipant
        from sqlmodel import Session, select
        from app.database import engine
        from decimal import Decimal
        import uuid
        from datetime import datetime

        split_data = context.user_data.get("split_quick_data", {})
        amount = split_data.get("amount")
        description = split_data.get("description", "Split expense")
        method = split_data.get("method")
        user_id = split_data.get("user_id")

        # Parse friend names - handle both "john alice" and "john, alice"
        # Split by comma first, then by space, and filter empty strings
        # Reject patterns with colons (those are for custom amounts)
        friend_names = []
        for part in message_text.replace(",", " ").split():
            cleaned = part.strip()
            if (
                cleaned
                and ":" not in cleaned  # Reject "sankar:100" patterns
                and not cleaned.startswith(":")
                and cleaned.lower() not in ["me", "i"]
            ):
                friend_names.append(cleaned)

        # If no valid friend names found, check if user might be entering amounts instead
        if not friend_names:
            await update.message.reply_text(
                "❌ No valid friend names found.\n\n"
                "Please enter friend names only (no amounts yet).\n"
                "Example: <code>sankar mukesh</code>",
                parse_mode="HTML",
            )
            return

        with Session(engine) as session:
            db_user = session.exec(select(User).where(User.id == user_id)).first()

            if not db_user:
                await update.message.reply_text("❌ User not found.")
                return

            # Find friends
            friends = []
            for name in friend_names:
                friend = session.exec(
                    select(Friend).where(
                        Friend.user_id == db_user.id,
                        Friend.friend_name.ilike(f"%{name}%"),
                    )
                ).first()
                if friend:
                    friends.append(friend)
                else:
                    await update.message.reply_text(
                        f"❌ Friend '{name}' not found. Use /addfriend to add them first."
                    )
                    return

            if not friends:
                await update.message.reply_text("❌ No valid friends found.")
                return

            # Create split
            split = ExpenseSplit(
                id=uuid.uuid4(),
                user_id=db_user.id,
                total_amount=amount,
                description=description or "Split expense",
                split_method="equal" if method == "equal" else "unequal",
                paid_by_user=True,
                status="active",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            session.add(split)
            session.flush()

            # Calculate shares
            if method == "equal":
                # Equal split among all (including user)
                total_people = len(friends) + 1
                share_per_person = amount / Decimal(total_people)

                # Add user as participant
                user_participant = SplitParticipant(
                    id=uuid.uuid4(),
                    expense_split_id=split.id,
                    participant_type="self",
                    participant_id=db_user.id,
                    participant_name=db_user.first_name or "You",
                    share_amount=share_per_person,
                    paid_amount=amount,
                    status="settled",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
                session.add(user_participant)

                # Add friends
                for friend in friends:
                    participant = SplitParticipant(
                        id=uuid.uuid4(),
                        expense_split_id=split.id,
                        participant_type="friend",
                        participant_id=friend.id,
                        participant_name=friend.friend_name,
                        share_amount=share_per_person,
                        paid_amount=Decimal(0),
                        status="pending",
                        created_at=datetime.utcnow(),
                        updated_at=datetime.utcnow(),
                    )
                    session.add(participant)

                session.commit()

                friend_list = ", ".join([f.friend_name for f in friends])
                await update.message.reply_text(
                    f"✅ <b>Split Created!</b>\n\n"
                    f"💰 Total: ₹{amount}\n"
                    f"📝 {description or 'Split expense'}\n"
                    f"👥 With: {friend_list}\n\n"
                    f"⚖️ Each person owes: ₹{share_per_person:.2f}\n"
                    f"💳 You paid: ₹{amount}\n"
                    f"📊 You get back: ₹{share_per_person * len(friends):.2f}",
                    parse_mode="HTML",
                )
            else:
                # Custom split - commit the split first, then ask for amounts
                session.commit()

                friend_examples = " ".join(
                    [
                        f"{f.friend_name}:{int(amount / (len(friends) + 1))}"
                        for f in friends
                    ]
                )
                await update.message.reply_text(
                    f"📊 <b>Custom Split</b>\n"
                    f"💰 Total: ₹{amount}\n"
                    f"👥 Split with: {', '.join([f.friend_name for f in friends])}\n\n"
                    f"<b>Enter how much each person owes:</b>\n"
                    f"Format: <code>me:amount {friend_examples}</code>\n\n"
                    f"Example: <code>me:100 {friend_examples}</code>\n\n"
                    f"⚠️ Amounts must add up to ₹{amount}",
                    parse_mode="HTML",
                )
                context.user_data["awaiting_custom_amounts"] = True
                context.user_data["split_friends_list"] = friends
                context.user_data["split_id"] = str(
                    split.id
                )  # Store as string for consistency
                return

        # Clear all split-related states
        context.user_data.pop("awaiting_split_friends", None)
        context.user_data.pop("split_quick_data", None)
        context.user_data.pop("quick_amount", None)
        context.user_data.pop("quick_description", None)

    elif context.user_data.get("awaiting_settle_friend"):
        # Complete settlement transaction
        from app.models.user import User
        from app.models.friend import Friend, PeerTransaction
        from sqlmodel import Session, select
        from app.database import engine
        import uuid
        from datetime import datetime

        friend_name = message_text
        amount = context.user_data.get("quick_settle_amount")
        description = context.user_data.get("quick_settle_description", "Settlement")
        direction = context.user_data.get("settle_direction")

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if db_user:
                # Find friend
                friend = session.exec(
                    select(Friend).where(
                        Friend.user_id == db_user.id,
                        Friend.friend_name.ilike(f"%{friend_name}%"),
                    )
                ).first()

                if not friend:
                    await update.message.reply_text(
                        f"❌ Friend '{friend_name}' not found.\n"
                        f"Use /addfriend {friend_name} to add them first."
                    )
                    context.user_data.clear()
                    return

                # Mark split participants as settled up to the settlement amount
                from app.models.split import ExpenseSplit, SplitParticipant

                # Get all active splits with this friend
                active_splits = session.exec(
                    select(ExpenseSplit).where(
                        ExpenseSplit.user_id == db_user.id,
                        ExpenseSplit.status == "active",
                    )
                ).all()

                remaining_amount = amount
                settled_count = 0

                for split in active_splits:
                    if remaining_amount <= 0:
                        break

                    # Check if friend is in this split
                    friend_participant = session.exec(
                        select(SplitParticipant).where(
                            SplitParticipant.expense_split_id == split.id,
                            SplitParticipant.participant_type == "friend",
                            SplitParticipant.participant_id == friend.id,
                            SplitParticipant.status != "settled",
                        )
                    ).first()

                    user_participant = session.exec(
                        select(SplitParticipant).where(
                            SplitParticipant.expense_split_id == split.id,
                            SplitParticipant.participant_type == "self",
                            SplitParticipant.status != "settled",
                        )
                    ).first()

                    if not friend_participant or not user_participant:
                        continue

                    # Calculate who owes whom in this split
                    friend_net = (
                        friend_participant.share_amount - friend_participant.paid_amount
                    )

                    # If direction is "i_paid" and friend_net is negative, I'm settling my debt
                    # If direction is "they_paid" and friend_net is positive, they're settling their debt
                    if (direction == "i_paid" and friend_net < 0) or (
                        direction == "they_paid" and friend_net > 0
                    ):
                        settle_amount = min(abs(friend_net), remaining_amount)

                        # Mark both participants as settled or partially settled
                        if settle_amount >= abs(friend_net):
                            friend_participant.status = "settled"
                            friend_participant.paid_amount = (
                                friend_participant.share_amount
                            )
                            user_participant.status = "settled"
                            user_participant.paid_amount = user_participant.share_amount
                            settled_count += 1
                        else:
                            # Partial settlement
                            if direction == "i_paid":
                                user_participant.paid_amount += settle_amount
                            else:
                                friend_participant.paid_amount += settle_amount

                        session.add(friend_participant)
                        session.add(user_participant)
                        remaining_amount -= settle_amount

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

                direction_text = (
                    "💸 You paid them" if direction == "i_paid" else "💰 They paid you"
                )

                if settled_count > 0:
                    await update.message.reply_text(
                        f"✅ <b>Settlement Recorded!</b>\n\n"
                        f"💰 Amount: ₹{amount}\n"
                        f"👤 Friend: {friend.friend_name}\n"
                        f"📝 {direction_text}\n"
                        f"📊 {settled_count} split(s) marked as settled\n\n"
                        f"Use /balances to view updated balances.",
                        parse_mode="HTML",
                    )
                else:
                    await update.message.reply_text(
                        f"⚠️ <b>Settlement Amount Recorded</b>\n\n"
                        f"💰 Amount: ₹{amount}\n"
                        f"👤 Friend: {friend.friend_name}\n"
                        f"📝 {direction_text}\n\n"
                        f"Note: No matching unsettled splits found. "
                        f"The amount may not match any pending split balances.\n"
                        f"Use /splits to view pending splits.",
                        parse_mode="HTML",
                    )

        context.user_data.pop("awaiting_settle_friend", None)
        context.user_data.pop("quick_settle_amount", None)
        context.user_data.pop("quick_settle_description", None)
        context.user_data.pop("settle_direction", None)
    # Handle edit transaction flows
    elif context.user_data.get("awaiting_edit_amount"):
        # Edit transaction amount
        try:
            new_amount = Decimal(message_text)
            transaction_id = context.user_data.get("editing_transaction_id")

            with Session(engine) as session:
                from app.models.transaction import Transaction
                import uuid

                transaction = session.get(Transaction, uuid.UUID(transaction_id))
                if transaction:
                    old_amount = transaction.amount
                    transaction.amount = new_amount
                    transaction.updated_at = datetime.utcnow()
                    session.add(transaction)
                    session.commit()

                    await update.message.reply_text(
                        f"✅ Amount updated!\n\n"
                        f"Old: ₹{old_amount}\n"
                        f"New: ₹{new_amount}"
                    )
                else:
                    await update.message.reply_text("❌ Transaction not found.")
        except ValueError:
            await update.message.reply_text(
                "❌ Invalid amount. Please enter a valid number."
            )
            return

        context.user_data.pop("awaiting_edit_amount", None)
        context.user_data.pop("editing_transaction_id", None)
        context.user_data.pop("editing_field", None)

    elif context.user_data.get("awaiting_edit_merchant"):
        # Edit transaction merchant
        transaction_id = context.user_data.get("editing_transaction_id")

        with Session(engine) as session:
            from app.models.transaction import Transaction
            import uuid

            transaction = session.get(Transaction, uuid.UUID(transaction_id))
            if transaction:
                old_merchant = transaction.merchant
                transaction.merchant = message_text
                transaction.updated_at = datetime.utcnow()
                session.add(transaction)
                session.commit()

                await update.message.reply_text(
                    f"✅ Merchant updated!\n\n"
                    f"Old: {old_merchant}\n"
                    f"New: {message_text}"
                )
            else:
                await update.message.reply_text("❌ Transaction not found.")

        context.user_data.pop("awaiting_edit_merchant", None)
        context.user_data.pop("editing_transaction_id", None)
        context.user_data.pop("editing_field", None)

    elif context.user_data.get("awaiting_edit_date"):
        # Edit transaction date
        transaction_id = context.user_data.get("editing_transaction_id")

        # Parse date
        from datetime import datetime

        date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"]
        parsed_date = None

        for fmt in date_formats:
            try:
                parsed_date = datetime.strptime(message_text, fmt)
                break
            except ValueError:
                continue

        if not parsed_date:
            await update.message.reply_text(
                "❌ Invalid date format.\n\n"
                "Please use: YYYY-MM-DD or DD/MM/YYYY\n"
                "Example: 2026-01-15 or 15/01/2026"
            )
            return

        with Session(engine) as session:
            from app.models.transaction import Transaction
            import uuid

            transaction = session.get(Transaction, uuid.UUID(transaction_id))
            if transaction:
                old_date = transaction.transaction_date
                transaction.transaction_date = parsed_date
                transaction.updated_at = datetime.utcnow()
                session.add(transaction)
                session.commit()

                await update.message.reply_text(
                    f"✅ Date updated!\n\n"
                    f"Old: {old_date.strftime('%d %b %Y')}\n"
                    f"New: {parsed_date.strftime('%d %b %Y')}"
                )
            else:
                await update.message.reply_text("❌ Transaction not found.")

        context.user_data.pop("awaiting_edit_date", None)
        context.user_data.pop("editing_transaction_id", None)
        context.user_data.pop("editing_field", None)
    # Handle card editing flows
    elif context.user_data.get("awaiting_card_name"):
        # Edit card name
        card_id = context.user_data.get("editing_card_id")

        with Session(engine) as session:
            from app.models.credit_card import CreditCard
            import uuid

            card = session.get(CreditCard, uuid.UUID(card_id))
            if card:
                old_name = card.card_name
                card.card_name = message_text
                card.updated_at = datetime.utcnow()
                session.add(card)
                session.commit()

                await update.message.reply_text(
                    f"✅ Card name updated!\n\n"
                    f"Old: {old_name}\n"
                    f"New: {message_text}"
                )
            else:
                await update.message.reply_text("❌ Card not found.")

        context.user_data.pop("awaiting_card_name", None)
        context.user_data.pop("editing_card_id", None)
        context.user_data.pop("editing_card_field", None)

    elif context.user_data.get("awaiting_card_limit"):
        # Edit card monthly limit
        card_id = context.user_data.get("editing_card_id")

        try:
            new_limit = Decimal(message_text.replace(",", ""))

            with Session(engine) as session:
                from app.models.credit_card import CreditCard
                import uuid

                card = session.get(CreditCard, uuid.UUID(card_id))
                if card:
                    old_limit = card.monthly_limit
                    card.monthly_limit = new_limit
                    card.updated_at = datetime.utcnow()
                    session.add(card)
                    session.commit()

                    await update.message.reply_text(
                        f"✅ Monthly limit updated!\n\n"
                        f"Old: ₹{old_limit:,.0f if old_limit else 0}\n"
                        f"New: ₹{new_limit:,.0f}"
                    )
                else:
                    await update.message.reply_text("❌ Card not found.")
        except ValueError:
            await update.message.reply_text(
                "❌ Invalid amount. Please enter a valid number."
            )
            return

        context.user_data.pop("awaiting_card_limit", None)
        context.user_data.pop("editing_card_id", None)
        context.user_data.pop("editing_card_field", None)

    elif context.user_data.get("awaiting_card_billing"):
        # Edit card billing day
        card_id = context.user_data.get("editing_card_id")

        try:
            billing_day = int(message_text)
            if billing_day < 1 or billing_day > 31:
                await update.message.reply_text(
                    "❌ Billing day must be between 1 and 31."
                )
                return

            with Session(engine) as session:
                from app.models.credit_card import CreditCard
                import uuid

                card = session.get(CreditCard, uuid.UUID(card_id))
                if card:
                    old_day = card.billing_day
                    card.billing_day = billing_day
                    card.updated_at = datetime.utcnow()
                    session.add(card)
                    session.commit()

                    await update.message.reply_text(
                        f"✅ Billing day updated!\n\n"
                        f"Old: {old_day if old_day else 'Not set'}\n"
                        f"New: {billing_day}"
                    )
                else:
                    await update.message.reply_text("❌ Card not found.")
        except ValueError:
            await update.message.reply_text(
                "❌ Invalid day. Please enter a number between 1 and 31."
            )
            return

        context.user_data.pop("awaiting_card_billing", None)
        context.user_data.pop("editing_card_id", None)
        context.user_data.pop("editing_card_field", None)
