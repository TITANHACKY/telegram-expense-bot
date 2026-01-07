"""
Telegram bot command handlers
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from sqlmodel import Session, select
from datetime import datetime
import uuid

from app.database import engine
from app.models.user import User
from app.models.transaction import Transaction, TransactionCategory
from app.models.credit_card import CreditCard
from app.models.friend import Friend, PeerTransaction
from app.models.recurring_payment import RecurringPayment
from app.models.split import ExpenseSplit, SplitParticipant
from app.services.transaction_service import TransactionService
from app.services.analytics_service import AnalyticsService
from app.telegram.keyboards import get_category_keyboard
from decimal import Decimal
from sqlalchemy import func


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /start command - Initialize bot and register user
    """
    from app.telegram.keyboards import get_main_menu_keyboard

    user = update.effective_user

    # Create or update user in database
    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            # New user
            db_user = User(
                telegram_id=user.id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name,
                last_activity=datetime.utcnow(),
            )
            session.add(db_user)
            session.commit()

            keyboard = get_main_menu_keyboard()
            await update.message.reply_text(
                f"👋 Welcome {user.first_name}!\n\n"
                "I'm your personal expense management assistant.\n\n"
                "Here's what I can help you with:\n"
                "💰 Track expenses and income\n"
                "💳 Manage multiple cards\n"
                "👥 Split expenses with friends\n"
                "📊 Analyze spending patterns\n"
                "🔔 Get subscription reminders\n\n"
                "Choose an option below to get started:",
                reply_markup=keyboard,
            )
        else:
            # Existing user
            db_user.last_activity = datetime.utcnow()
            session.add(db_user)
            session.commit()

            keyboard = get_main_menu_keyboard()
            await update.message.reply_text(
                f"👋 Welcome back, {user.first_name}!\n\n" "What would you like to do?",
                reply_markup=keyboard,
            )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /help command - Show all available commands
    """
    help_text = """📚 <b>Available Commands</b>

<b>💰 Transactions:</b>
/add &lt;amount&gt; &lt;merchant&gt; [desc] - Add manual transaction
/addpast &lt;date&gt; &lt;amount&gt; &lt;merchant&gt; &lt;desc&gt; - Add past transaction
/transactions [days] - View transactions (filter by days)
/categories - View spending categories
/search &lt;query&gt; - Search transactions by merchant/amount

<b>💳 Cards:</b>
/cards - View your cards
/addcard &lt;name&gt; &lt;issuer&gt; &lt;digits&gt; - Add new card
/cardusage - View card utilization & limits

<b>� Loans &amp; EMIs:</b>
/addloan - Record a loan (interactive)
/loanpay - Record loan repayment (interactive)
/loans - View all loans with balances
/deleteloan - Delete a loan record (interactive)
/addemi - Create EMI with schedule (interactive)
/emipay - Record EMI payment (interactive)
/emis - View all EMIs with payment schedule
/deleteemi - Delete an EMI record (interactive)

<b>🔄 Transfers &amp; Wallets:</b>
/transfer - Transfer between own accounts (interactive)
/addwallet - Add digital wallet (interactive)
/walletload - Load money to wallet (interactive)
/wallets - View all wallets with balances

<b>�👥 Friends &amp; Direct Debts:</b>
/friends - List all friends
/addfriend &lt;name&gt; - Add a new friend
/borrow &lt;amount&gt; &lt;friend&gt; &lt;reason&gt; - You borrowed from friend
/lend &lt;amount&gt; &lt;friend&gt; &lt;reason&gt; - You lent to friend
/balances - Show net balances with friends

<b>🍕 Expense Splits:</b>
/split - Create split (interactive guide)
/split &lt;amt&gt; &lt;friend1&gt; &lt;friend2&gt; ... &lt;desc&gt; - Quick equal split
/split &lt;amt&gt; me:&lt;x&gt; &lt;friend&gt;:&lt;y&gt; ... &lt;desc&gt; - Quick custom split
/splitpast &lt;date&gt; &lt;amt&gt; &lt;friends&gt; &lt;desc&gt; - Past date split
/friendpaid &lt;amount&gt; &lt;friend&gt; &lt;desc&gt; - Friend paid for you
/friendpaidpast &lt;date&gt; &lt;amt&gt; &lt;friend&gt; &lt;desc&gt; - Past friend payment
/splits - View all active splits with net balances
/settle &lt;split_id&gt; - Mark a split as settled
/settlewith &lt;friend&gt; - Settle all splits with friend
/recordsettlement &lt;amt&gt; &lt;friend&gt; &lt;ipaid|theypaid&gt; - Record settlement
/markassettled &lt;friend&gt; - Mark balanced transactions as settled

<b>🔄 Recurring Payments:</b>
/recurring - View active subscriptions
/addrecurring - Add new subscription (interactive)

<b>📊 Analytics &amp; Budgets:</b>
/stats [days] - View spending analytics (7/30/90/365 days)
/trends - View spending trends by category (6 months)
/categories - View category breakdown with percentages
/setbudget &lt;category&gt; &lt;amount&gt; - Set monthly budget
/budgetstatus - Track budget vs actual spending

<b>⚙️ Settings:</b>
/settings - Configure timezone, currency, language
/cancel - Cancel current operation and clear state

<b>💡 Quick Actions:</b>
Just send an amount to get action buttons!
• <code>500</code> - Shows quick action menu
• <code>500 for coffee</code> - Pre-fills description

<b>Examples:</b>
• Add expense: <code>/add 500 Starbucks</code> or <code>/add 500 Starbucks Coffee</code>
• Add past: <code>/addpast 2026-01-03 500 Starbucks Coffee</code>
• Quick split: <code>/split 600 John Alice Dinner</code>
• Custom split: <code>/split 70 me:10 John:20 Alice:40 Lunch</code>
• Interactive: <code>/split</code> (follow prompts)
• Friend paid: <code>/friendpaid 150 John Coffee</code>
• Record settlement: <code>/recordsettlement 500 John ipaid</code>
• Search: <code>/search Starbucks</code> or <code>/search 500</code>
• Filter by date: <code>/transactions 30</code> (last 30 days)
• Set budget: <code>/setbudget Food 10000</code>

Need help? Use /start to begin or contact support."""

    await update.message.reply_text(help_text, parse_mode="HTML")


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /cancel command - Cancel current operation and clear state
    """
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
        "markassettled_friend_id",
        "markassettled_friend_name",
    ]

    cleared_any = False
    for key in keys_to_clear:
        if key in context.user_data:
            context.user_data.pop(key)
            cleared_any = True

    if cleared_any:
        await update.message.reply_text(
            "✅ <b>Cancelled</b>\n\n"
            "All pending operations cleared. Send an amount to start again, or use /help to see commands.",
            parse_mode="HTML",
        )
    else:
        await update.message.reply_text(
            "ℹ️ No pending operations to cancel.\n\n"
            "Use /help to see available commands.",
            parse_mode="HTML",
        )


async def add_transaction_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /add command - Add manual transaction
    Usage: /add <amount> <merchant> [description]
    """
    if len(context.args) < 2:
        await update.message.reply_text(
            "❌ Usage: /add <amount> <merchant> [description]\n"
            "Examples:\n"
            "• /add 500 Starbucks\n"
            "• /add 500 Starbucks Coffee and snack",
            parse_mode="HTML",
        )
        return

    try:
        amount = float(context.args[0])
        merchant = context.args[1]
        description = " ".join(context.args[2:]) if len(context.args) > 2 else merchant

        # Store transaction data in context for callback
        context.user_data["pending_transaction"] = {
            "amount": Decimal(str(amount)),
            "merchant": merchant,
            "description": description,
            "transaction_date": datetime.utcnow(),
        }

        # Get categories for selection
        user = update.effective_user
        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()
            if db_user:
                categories = session.exec(
                    select(TransactionCategory).where(
                        TransactionCategory.user_id == db_user.id
                    )
                ).all()

                keyboard = get_category_keyboard(categories)

                await update.message.reply_text(
                    f"💰 Adding transaction:\n"
                    f"Amount: ₹{amount}\n"
                    f"Merchant: {merchant}\n"
                    f"Description: {description}\n\n"
                    "Please select a category:",
                    reply_markup=keyboard,
                )
            else:
                await update.message.reply_text(
                    "❌ User not found. Please use /start first."
                )

    except ValueError:
        await update.message.reply_text(
            "❌ Invalid amount. Please enter a valid number.\n"
            "Example: /add 500 Starbucks"
        )


async def transactions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /transactions command - View ALL recent transactions
    Shows: Regular transactions + Split shares + Peer transactions (lend/borrow)
    Usage: /transactions [days] - Show last N days (default: all)
    """
    user = update.effective_user

    # Parse date filter
    days = None
    if context.args:
        try:
            days = int(context.args[0])
        except:
            pass

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Date filter
        from datetime import datetime, timedelta

        start_date = None
        if days:
            start_date = datetime.now() - timedelta(days=days)

        # Gather all transactions from different sources
        all_transactions = []

        # 1. Regular transactions
        regular_query = select(Transaction).where(
            Transaction.user_id == db_user.id, Transaction.deleted_at.is_(None)
        )
        if start_date:
            regular_query = regular_query.where(
                Transaction.transaction_date >= start_date
            )

        regular_txns = session.exec(
            regular_query.order_by(Transaction.transaction_date.desc())
        ).all()

        for txn in regular_txns:
            # Load category separately if needed
            category_name = "Uncategorized"
            if txn.category_id:
                category = session.exec(
                    select(TransactionCategory).where(
                        TransactionCategory.id == txn.category_id
                    )
                ).first()
                if category:
                    category_name = category.name

            all_transactions.append(
                {
                    "id": str(txn.id),
                    "date": txn.transaction_date,
                    "type": "regular",
                    "icon": "🔴" if txn.transaction_type == "debit" else "🟢",
                    "amount": txn.amount,
                    "description": txn.merchant,
                    "category": category_name,
                }
            )

        # 2. Split transactions (user's share)
        from app.models.split import ExpenseSplit, SplitParticipant

        split_query = select(ExpenseSplit).where(ExpenseSplit.user_id == db_user.id)
        if start_date:
            split_query = split_query.where(ExpenseSplit.created_at >= start_date)

        splits = session.exec(
            split_query.order_by(ExpenseSplit.created_at.desc())
        ).all()

        for split in splits:
            # Get user's participant record
            user_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_type == "self",
                )
            ).first()

            if user_participant:
                # User's expense is their share amount
                all_transactions.append(
                    {
                        "id": str(split.id),
                        "date": split.created_at,
                        "type": "split",
                        "icon": "🍕",
                        "amount": user_participant.share_amount,
                        "description": f"My share: {split.description}",
                        "category": "Split Expense",
                    }
                )

        # 3. Peer transactions (lend/borrow)
        from app.models.friend import PeerTransaction, Friend

        peer_query = select(PeerTransaction).where(
            PeerTransaction.user_id == db_user.id
        )
        if start_date:
            peer_query = peer_query.where(
                PeerTransaction.transaction_date >= start_date
            )

        peer_txns = session.exec(
            peer_query.order_by(PeerTransaction.transaction_date.desc())
        ).all()

        for peer_txn in peer_txns:
            friend = session.get(Friend, peer_txn.friend_id)
            if peer_txn.transaction_type == "lend":
                all_transactions.append(
                    {
                        "id": str(peer_txn.id),
                        "date": peer_txn.transaction_date,
                        "type": "lend",
                        "icon": "📤",
                        "amount": peer_txn.amount,
                        "description": f"Lent to {friend.friend_name}: {peer_txn.description}",
                        "category": (
                            "Lend" if peer_txn.status == "settled" else "Lend (Pending)"
                        ),
                    }
                )
            else:  # borrow
                all_transactions.append(
                    {
                        "id": str(peer_txn.id),
                        "date": peer_txn.transaction_date,
                        "type": "borrow",
                        "icon": "📥",
                        "amount": peer_txn.amount,
                        "description": f"Borrowed from {friend.friend_name}: {peer_txn.description}",
                        "category": (
                            "Borrow"
                            if peer_txn.status == "settled"
                            else "Borrow (Pending)"
                        ),
                    }
                )

        # Sort all transactions by date
        all_transactions.sort(key=lambda x: x["date"], reverse=True)

        # Take top 20
        all_transactions = all_transactions[:20]

        if not all_transactions:
            await update.message.reply_text(
                "📊 No transactions found.\n\n"
                "💡 Transactions include:\n"
                "• Regular expenses (/add)\n"
                "• Your share from splits\n"
                "• Money lent/borrowed"
            )
            return

        text = "📊 <b>All Transactions</b>\n"
        text += f"(Showing {len(all_transactions)} most recent)\n\n"

        for txn in all_transactions:
            text += f"{txn['icon']} <b>₹{txn['amount']}</b> - {txn['description']}\n"
            text += (
                f"   📁 {txn['category']} | 📅 {txn['date'].strftime('%d %b %Y')}\n"
            )
            text += f"   ID: <code>{txn['id']}</code>\n\n"

        text += "\n💡 Use /categories to see spending by category"

        await update.message.reply_text(text, parse_mode="HTML")


async def cards_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /cards command - View cards with interactive management buttons
    """
    from app.telegram.keyboards import get_card_action_keyboard

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        cards = session.exec(
            select(CreditCard).where(
                CreditCard.user_id == db_user.id, CreditCard.is_active == True
            )
        ).all()

        if not cards:
            keyboard = [
                [InlineKeyboardButton("➕ Add New Card", callback_data="card_add_new")]
            ]
            await update.message.reply_text(
                "💳 No cards found.\n\n"
                "Add your first card using the button below:",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
            return

        text = "💳 <b>Your Cards:</b>\n\n"

        for i, card in enumerate(cards, 1):
            text += f"<b>{i}. {card.card_name}</b> ({card.card_issuer})\n"
            text += f"   Card: **** {card.last_4_digits}\n"
            if card.monthly_limit:
                used = card.current_balance or 0
                utilization = (
                    (used / card.monthly_limit * 100) if card.monthly_limit > 0 else 0
                )
                text += f"   Limit: ₹{card.monthly_limit:,.0f} | Used: ₹{used:,.0f} ({utilization:.0f}%)\n"

            # Add action buttons for this card
            keyboard = get_card_action_keyboard(str(card.id))
            await update.message.reply_text(
                text, parse_mode="HTML", reply_markup=keyboard
            )
            text = ""  # Reset for next card

        # Add "Add New Card" button at the end
        keyboard = [
            [InlineKeyboardButton("➕ Add New Card", callback_data="card_add_new")]
        ]
        await update.message.reply_text(
            "\n💡 Manage your cards using the buttons above.",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


async def friends_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /friends command - List friends with interactive action buttons
    """
    from app.telegram.keyboards import get_friend_action_keyboard

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        friends = session.exec(select(Friend).where(Friend.user_id == db_user.id)).all()

        if not friends:
            keyboard = [
                [
                    InlineKeyboardButton(
                        "➕ Add New Friend", callback_data="friend_add_new"
                    )
                ]
            ]
            await update.message.reply_text(
                "👥 No friends found.\n\n"
                "Add your first friend using the button below:",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
            return

        text = "👥 <b>Your Friends:</b>\n\n"

        for i, friend in enumerate(friends, 1):
            friend_text = f"<b>{i}. {friend.friend_name}</b>\n"
            if friend.friend_phone:
                friend_text += f"   📱 {friend.friend_phone}\n"
            if friend.friend_upi:
                friend_text += f"   💳 {friend.friend_upi}\n"

            # Add action buttons for this friend
            keyboard = get_friend_action_keyboard(str(friend.id))
            await update.message.reply_text(
                friend_text, parse_mode="HTML", reply_markup=keyboard
            )

        # Add "Add New Friend" button at the end
        keyboard = [
            [InlineKeyboardButton("➕ Add New Friend", callback_data="friend_add_new")]
        ]
        await update.message.reply_text(
            "\n💡 Manage your friends using the buttons above.",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /stats command - View analytics with date range options
    Usage: /stats [7|30|90|365] - Show stats for last N days (default: current month)
    """
    user = update.effective_user

    # Parse days parameter
    days = None
    if context.args:
        try:
            days = int(context.args[0])
        except:
            pass

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Calculate date range
        from datetime import timedelta

        if days:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            period_text = f"Last {days} Days"
        else:
            # Current month by default
            start_date = datetime.utcnow().replace(
                day=1, hour=0, minute=0, second=0, microsecond=0
            )
            end_date = datetime.utcnow()
            period_text = "This Month"

        summary = AnalyticsService.get_spending_summary(
            session, db_user.id, start_date, end_date
        )

        text = f"📊 <b>Spending Analytics ({period_text})</b>\n\n"
        text += f"💸 Total Spent: ₹{summary['total_debit']:.2f}\n"
        text += f"💰 Total Earned: ₹{summary['total_credit']:.2f}\n"
        text += f"📈 Net: ₹{summary['net']:.2f}\n"
        text += f"🔢 Transactions: {summary['transaction_count']}\n"
        text += f"📊 Average: ₹{summary['average_transaction']:.2f}\n\n"

        # Add quick filters
        text += "<i>Quick filters:</i>\n"
        text += "• <code>/stats 7</code> - Last 7 days\n"
        text += "• <code>/stats 30</code> - Last 30 days\n"
        text += "• <code>/stats 90</code> - Last 90 days\n"
        text += "• <code>/stats 365</code> - Last year"

        await update.message.reply_text(text, parse_mode="HTML")


async def markassettled_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /markassettled command - Mark all pending transactions with a friend as settled
    when balances are 0 (transactions offset each other)
    Usage: /markassettled <friend_name>
    """
    if len(context.args) < 1:
        await update.message.reply_text(
            "❌ Usage: /markassettled &lt;friend_name&gt;\n"
            "Example: /markassettled John\n\n"
            "This marks all pending transactions as settled when your balance is 0.",
            parse_mode="HTML",
        )
        return

    friend_name = " ".join(context.args)
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find friend
        friend = session.exec(
            select(Friend).where(
                Friend.user_id == db_user.id,
                Friend.friend_name.ilike(f"%{friend_name}%"),
            )
        ).first()

        if not friend:
            await update.message.reply_text(
                f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
            )
            return

        # Calculate current balance (peer transactions + splits)
        # Peer transactions balance
        lent = session.exec(
            select(func.coalesce(func.sum(PeerTransaction.amount), 0)).where(
                PeerTransaction.user_id == db_user.id,
                PeerTransaction.friend_id == friend.id,
                PeerTransaction.transaction_type == "lend",
                PeerTransaction.status != "settled",
            )
        ).one() or Decimal(0)

        borrowed = session.exec(
            select(func.coalesce(func.sum(PeerTransaction.amount), 0)).where(
                PeerTransaction.user_id == db_user.id,
                PeerTransaction.friend_id == friend.id,
                PeerTransaction.transaction_type == "borrow",
                PeerTransaction.status != "settled",
            )
        ).one() or Decimal(0)

        peer_balance = lent - borrowed

        # Splits balance - get friend's net (share - paid)
        splits = session.exec(
            select(ExpenseSplit).where(
                ExpenseSplit.user_id == db_user.id,
                ExpenseSplit.status == "active",
            )
        ).all()

        split_balance = Decimal(0)
        for split in splits:
            friend_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_id == friend.id,
                    SplitParticipant.participant_type == "friend",
                    SplitParticipant.status == "pending",
                )
            ).first()

            if friend_participant:
                # Positive net = friend owes you, Negative net = you owe friend
                friend_net = (
                    friend_participant.share_amount - friend_participant.paid_amount
                )
                split_balance += friend_net

        balance = peer_balance + split_balance

        if balance != 0:
            await update.message.reply_text(
                f"❌ Cannot mark as settled. Balance is not zero.\n\n"
                f"Current balance: "
                f"{f'{friend.friend_name} owes you ₹{balance:.2f}' if balance > 0 else f'You owe {friend.friend_name} ₹{abs(balance):.2f}'}\n\n"
                f"Settle the remaining balance first.",
                parse_mode="HTML",
            )
            return

        # Get all pending peer transactions
        pending_transactions = session.exec(
            select(PeerTransaction).where(
                PeerTransaction.user_id == db_user.id,
                PeerTransaction.friend_id == friend.id,
                PeerTransaction.status != "settled",
            )
        ).all()

        # Get all pending split participants for this friend
        pending_split_participants = []
        affected_splits = []
        for split in splits:
            friend_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_id == friend.id,
                    SplitParticipant.participant_type == "friend",
                    SplitParticipant.status == "pending",
                )
            ).first()

            if friend_participant:
                pending_split_participants.append(friend_participant)
                affected_splits.append(split)

        # Check if there's anything to settle
        if not pending_transactions and not pending_split_participants:
            await update.message.reply_text(
                f"✅ No pending transactions or splits with {friend.friend_name}."
            )
            return

        # Build preview message
        preview_msg = f"⚪ <b>{friend.friend_name} - Balanced (₹0.00)</b>\n\n"

        if peer_balance != 0:
            preview_msg += f"📊 <b>Direct Transactions:</b>\n"
            if lent > 0:
                preview_msg += f"   • Lent: ₹{lent:.2f}\n"
            if borrowed > 0:
                preview_msg += f"   • Borrowed: ₹{borrowed:.2f}\n"
            preview_msg += "\n"

        if split_balance != 0:
            preview_msg += f"🍕 <b>Expense Splits:</b>\n"
            if split_balance > 0:
                preview_msg += f"   • They owe: ₹{split_balance:.2f}\n"
            else:
                preview_msg += f"   • You owe: ₹{abs(split_balance):.2f}\n"
            preview_msg += "\n"

        preview_msg += f"<b>Will be marked as settled:</b>\n"

        if pending_transactions:
            preview_msg += f"✓ {len(pending_transactions)} peer transaction(s)\n"

        if pending_split_participants:
            preview_msg += f"✓ {len(pending_split_participants)} expense split(s)\n"

        # Store data for confirmation callback
        context.user_data["markassettled_friend_id"] = str(friend.id)
        context.user_data["markassettled_friend_name"] = friend.friend_name

        # Create inline keyboard for confirmation
        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Confirm Settlement",
                    callback_data=f"markassettled_confirm:{friend.id}",
                ),
                InlineKeyboardButton("❌ Cancel", callback_data="markassettled_cancel"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            preview_msg, parse_mode="HTML", reply_markup=reply_markup
        )


async def handle_markassettled_confirmation(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    """
    Handle inline button confirmation for /markassettled command
    """
    query = update.callback_query
    await query.answer()

    user = update.effective_user

    if query.data == "markassettled_cancel":
        context.user_data.pop("markassettled_friend_id", None)
        context.user_data.pop("markassettled_friend_name", None)
        await query.edit_message_text("❌ Settlement cancelled.")
        return

    # Extract friend_id from callback data
    _, friend_id_str = query.data.split(":")
    stored_friend_id = context.user_data.get("markassettled_friend_id")

    if friend_id_str != stored_friend_id:
        await query.edit_message_text("❌ Invalid confirmation. Please try again.")
        return

    friend_id = uuid.UUID(friend_id_str)
    friend_name = context.user_data.get("markassettled_friend_name", "")

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await query.edit_message_text("❌ User not found.")
            return

        friend = session.exec(
            select(Friend).where(Friend.id == friend_id, Friend.user_id == db_user.id)
        ).first()

        if not friend:
            await query.edit_message_text("❌ Friend not found.")
            return

        # Get pending peer transactions
        pending_transactions = session.exec(
            select(PeerTransaction).where(
                PeerTransaction.user_id == db_user.id,
                PeerTransaction.friend_id == friend.id,
                PeerTransaction.status != "settled",
            )
        ).all()

        # Calculate totals for display
        lent = sum(
            t.amount for t in pending_transactions if t.transaction_type == "lend"
        )
        borrowed = sum(
            t.amount for t in pending_transactions if t.transaction_type == "borrow"
        )

        # Get pending split participants
        splits = session.exec(
            select(ExpenseSplit).where(
                ExpenseSplit.user_id == db_user.id,
                ExpenseSplit.status == "active",
            )
        ).all()

        pending_split_participants = []
        affected_splits = []
        for split in splits:
            friend_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_id == friend.id,
                    SplitParticipant.participant_type == "friend",
                    SplitParticipant.status == "pending",
                )
            ).first()

            if friend_participant:
                pending_split_participants.append(friend_participant)
                affected_splits.append(split)

        # Mark all peer transactions as settled
        peer_count = 0
        for transaction in pending_transactions:
            transaction.status = "settled"
            transaction.settled_amount = transaction.amount
            transaction.settled_date = datetime.utcnow()
            transaction.updated_at = datetime.utcnow()
            session.add(transaction)
            peer_count += 1

        # Mark all split participants as settled
        split_count = 0
        for friend_participant in pending_split_participants:
            # Mark friend participant as settled
            friend_participant.status = "settled"
            friend_participant.paid_amount = friend_participant.share_amount
            session.add(friend_participant)

            # Also mark user participant as settled
            user_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id
                    == friend_participant.expense_split_id,
                    SplitParticipant.participant_type == "self",
                    SplitParticipant.participant_id == db_user.id,
                )
            ).first()
            if user_participant:
                user_participant.status = "settled"
                user_participant.paid_amount = user_participant.share_amount
                session.add(user_participant)

            split_count += 1

        # Check and mark entire splits as settled if all participants are settled
        splits_fully_settled = 0
        for split in affected_splits:
            all_participants = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id
                )
            ).all()

            if all(p.status == "settled" for p in all_participants):
                split.status = "settled"
                session.add(split)
                splits_fully_settled += 1

        session.commit()

        # Clean up user data
        context.user_data.pop("markassettled_friend_id", None)
        context.user_data.pop("markassettled_friend_name", None)

        result_msg = f"✅ <b>Marked as Settled!</b>\n\n"
        result_msg += f"👤 Friend: {friend.friend_name}\n"

        if peer_count > 0:
            result_msg += f"📊 {peer_count} peer transaction(s) settled\n"
            result_msg += f"   💰 Total: ₹{lent + borrowed:.2f}\n"

        if split_count > 0:
            result_msg += f"🍕 {split_count} expense split(s) settled\n"
            if splits_fully_settled > 0:
                result_msg += f"   ✅ {splits_fully_settled} split(s) fully completed\n"

        result_msg += f"\n🎉 All balances with {friend.friend_name} are now cleared!"

        await query.edit_message_text(result_msg, parse_mode="HTML")


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /settings command - Configure settings
    """
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Create settings menu
        settings_text = (
            "⚙️ <b>Settings</b>\n\n"
            f"<b>Current Settings:</b>\n"
            f"🌍 Timezone: {db_user.timezone}\n"
            f"💱 Currency: {db_user.default_currency}\n"
            f"🗣️ Language: {db_user.language}\n\n"
            "Select a setting to change:"
        )

        keyboard = [
            [
                InlineKeyboardButton(
                    "🌍 Change Timezone", callback_data="settings_timezone"
                ),
                InlineKeyboardButton(
                    "💱 Change Currency", callback_data="settings_currency"
                ),
            ],
            [
                InlineKeyboardButton(
                    "🗣️ Change Language", callback_data="settings_language"
                ),
                InlineKeyboardButton(
                    "🔔 Notifications", callback_data="settings_notifications"
                ),
            ],
            [
                InlineKeyboardButton("📧 Email Sync", callback_data="settings_email"),
                InlineKeyboardButton("📊 Export Data", callback_data="settings_export"),
            ],
            [
                InlineKeyboardButton("🔒 Privacy", callback_data="settings_privacy"),
                InlineKeyboardButton("ℹ️ About", callback_data="settings_about"),
            ],
        ]

        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            settings_text, parse_mode="HTML", reply_markup=reply_markup
        )


async def categories_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /categories command - View spending by category
    Shows aggregated spending from: Regular transactions + Split shares + Peer transactions
    """
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Aggregate spending by category from all sources
        from collections import defaultdict
        from app.models.split import ExpenseSplit, SplitParticipant
        from app.models.friend import PeerTransaction

        category_totals = defaultdict(Decimal)

        # 1. Regular transactions
        regular_txns = session.exec(
            select(Transaction).where(
                Transaction.user_id == db_user.id,
                Transaction.deleted_at.is_(None),
                Transaction.transaction_type == "debit",
            )
        ).all()

        for txn in regular_txns:
            cat_name = "Uncategorized"
            if txn.category_id:
                category = session.get(TransactionCategory, txn.category_id)
                if category:
                    cat_name = category.name
            category_totals[cat_name] += txn.amount

        # 2. Split transactions (user's share only)
        splits = session.exec(
            select(ExpenseSplit).where(ExpenseSplit.user_id == db_user.id)
        ).all()

        split_total = Decimal(0)
        for split in splits:
            user_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_type == "self",
                )
            ).first()

            if user_participant:
                split_total += user_participant.share_amount

        if split_total > 0:
            category_totals["🍕 Split Expenses"] = split_total

        # 3. Lend transactions (money out)
        lent_total = session.exec(
            select(func.coalesce(func.sum(PeerTransaction.amount), 0)).where(
                PeerTransaction.user_id == db_user.id,
                PeerTransaction.transaction_type == "lend",
            )
        ).one() or Decimal(0)

        if lent_total > 0:
            category_totals["📤 Money Lent"] = lent_total

        # 4. Borrow transactions (money in - not spending)
        # Don't include in spending categories

        if not category_totals:
            await update.message.reply_text(
                "📦 No spending found.\n\n"
                "💡 Start adding transactions:\n"
                "• /add 500 Coffee\n"
                "• Split bills with friends\n"
                "• Track money lent/borrowed"
            )
            return

        # Sort by amount (highest first)
        sorted_categories = sorted(
            category_totals.items(), key=lambda x: x[1], reverse=True
        )

        total_spending = sum(category_totals.values())

        text = "📊 <b>Spending by Category</b>\n\n"

        for cat_name, amount in sorted_categories:
            percentage = (amount / total_spending * 100) if total_spending > 0 else 0
            bar_length = int(percentage / 10)
            bar = "▓" * bar_length + "░" * (10 - bar_length)
            text += f"<b>{cat_name}</b>\n"
            text += f"₹{amount:,.2f} ({percentage:.1f}%)\n"
            text += f"{bar}\n\n"

        text += f"━━━━━━━━━━━━━━━━━━━━\n"
        text += f"<b>Total Spending: ₹{total_spending:,.2f}</b>\n\n"
        text += "💡 Use /stats for detailed analytics"

        await update.message.reply_text(text, parse_mode="HTML")


async def addcard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /addcard command - Add a new card
    Usage: /addcard <card_name> <issuer> <last_4_digits>
    """
    if len(context.args) < 3:
        await update.message.reply_text(
            "❌ Usage: /addcard &lt;card_name&gt; &lt;issuer&gt; &lt;last_4_digits&gt;\n"
            "Example: /addcard MyCard HDFC 1234",
            parse_mode="HTML",
        )
        return

    card_name = context.args[0]
    issuer = context.args[1]
    last_4_digits = context.args[2]

    if len(last_4_digits) != 4 or not last_4_digits.isdigit():
        await update.message.reply_text("❌ Last 4 digits must be exactly 4 numbers.")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        card = CreditCard(
            user_id=db_user.id,
            card_name=card_name,
            card_issuer=issuer,
            last_4_digits=last_4_digits,
            card_type="credit",
        )

        session.add(card)
        session.commit()

        await update.message.reply_text(
            f"✅ Card added successfully!\n\n"
            f"💳 {card_name} ({issuer})\n"
            f"**** {last_4_digits}"
        )


async def addfriend_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /addfriend command - Add a new friend
    Usage: /addfriend <name>
    """
    if len(context.args) < 1:
        await update.message.reply_text(
            "❌ Usage: /addfriend &lt;name&gt;\n" "Example: /addfriend John",
            parse_mode="HTML",
        )
        return

    friend_name = " ".join(context.args)
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        friend = Friend(user_id=db_user.id, friend_name=friend_name)

        session.add(friend)
        session.commit()

        await update.message.reply_text(
            f"✅ Friend added: {friend_name}\n\n"
            "You can now track expenses and debts with this friend."
        )


async def balances_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /balances command - Show comprehensive debt balances with friends and quick action buttons
    Combines both PeerTransactions (lend/borrow) and ExpenseSplits
    """
    from app.telegram.keyboards import get_balance_action_keyboard

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        friends = session.exec(select(Friend).where(Friend.user_id == db_user.id)).all()

        if not friends:
            await update.message.reply_text(
                "👥 No friends found.\n\n" "Use /addfriend to add friends first."
            )
            return

        text = "💰 <b>Balance Summary:</b>\n\n"
        has_balances = False

        for friend in friends:
            # === 1. Calculate from PeerTransactions (lend/borrow) ===
            all_lends = session.exec(
                select(PeerTransaction).where(
                    PeerTransaction.user_id == db_user.id,
                    PeerTransaction.friend_id == friend.id,
                    PeerTransaction.transaction_type == "lend",
                )
            ).all()

            all_borrows = session.exec(
                select(PeerTransaction).where(
                    PeerTransaction.user_id == db_user.id,
                    PeerTransaction.friend_id == friend.id,
                    PeerTransaction.transaction_type == "borrow",
                )
            ).all()

            peer_lent = sum(t.amount for t in all_lends if t.status != "settled")
            peer_borrowed = sum(t.amount for t in all_borrows if t.status != "settled")
            peer_balance = (
                peer_lent - peer_borrowed
            )  # Positive = they owe you, Negative = you owe them

            # === 2. Calculate from ExpenseSplits ===
            # Get all active splits where this friend is a participant
            active_splits = session.exec(
                select(ExpenseSplit).where(
                    ExpenseSplit.user_id == db_user.id, ExpenseSplit.status == "active"
                )
            ).all()

            split_balance = Decimal(0)
            for split in active_splits:
                # Find friend's participation
                friend_participant = session.exec(
                    select(SplitParticipant).where(
                        SplitParticipant.expense_split_id == split.id,
                        SplitParticipant.participant_type == "friend",
                        SplitParticipant.participant_id == friend.id,
                    )
                ).first()

                if friend_participant:
                    # Get user's participation in this split
                    user_participant = session.exec(
                        select(SplitParticipant).where(
                            SplitParticipant.expense_split_id == split.id,
                            SplitParticipant.participant_type == "self",
                        )
                    ).first()

                    # For each split with this friend, calculate their net balance
                    # Net = share_amount - paid_amount
                    # Positive net = they owe money
                    # Negative net = they are owed money (overpaid)

                    friend_net = Decimal(0)
                    if friend_participant.status != "settled":
                        friend_net = (
                            friend_participant.share_amount
                            - friend_participant.paid_amount
                        )

                    # split_balance: positive = they owe us, negative = we owe them
                    # Friend's positive net means they owe us
                    # Friend's negative net means we owe them
                    split_balance += friend_net

            # === 3. Combine both balances ===
            total_balance = peer_balance + split_balance

            # Only show if there are pending balances or transactions
            has_pending = (
                total_balance != 0
                or peer_lent > 0
                or peer_borrowed > 0
                or split_balance != 0
            )

            if has_pending:
                has_balances = True

                balance_text = ""

                # Main balance display
                if total_balance > 0:
                    balance_text += f"🟢 <b>{friend.friend_name}</b> owes you ₹{total_balance:.2f}\n"
                elif total_balance < 0:
                    balance_text += f"🔴 You owe <b>{friend.friend_name}</b> ₹{abs(total_balance):.2f}\n"
                else:
                    # Balance is 0 but has pending transactions that offset
                    balance_text += f"⚪ <b>{friend.friend_name}</b> - Balanced (pending transactions offset)\n"

                # Show breakdown
                if peer_lent > 0 or peer_borrowed > 0:
                    balance_text += f"   📊 Direct: Lent ₹{peer_lent:.2f} | Borrowed ₹{peer_borrowed:.2f}\n"

                if split_balance != 0:
                    if split_balance > 0:
                        balance_text += f"   🍕 Splits: They owe ₹{split_balance:.2f}\n"
                    else:
                        balance_text += (
                            f"   🍕 Splits: You owe ₹{abs(split_balance):.2f}\n"
                        )

                # Add quick action buttons
                keyboard = get_balance_action_keyboard(
                    str(friend.id), float(total_balance)
                )
                await update.message.reply_text(
                    balance_text, parse_mode="HTML", reply_markup=keyboard
                )

        if not has_balances:
            await update.message.reply_text(
                "💰 <b>Balance Summary:</b>\n\n" "All settled! No pending balances.",
                parse_mode="HTML",
            )


async def borrow_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /borrow command - Record borrowed money
    Usage: /borrow <amount> <friend_name> <reason>
    """
    if len(context.args) < 3:
        await update.message.reply_text(
            "❌ Usage: /borrow &lt;amount&gt; &lt;friend_name&gt; &lt;reason&gt;\n"
            "Example: /borrow 500 John Lunch",
            parse_mode="HTML",
        )
        return

    try:
        amount = Decimal(context.args[0])
        friend_name = context.args[1]
        reason = " ".join(context.args[2:])
    except:
        await update.message.reply_text("❌ Invalid amount.")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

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
                "Use /addfriend to add them first."
            )
            return

        transaction = PeerTransaction(
            user_id=db_user.id,
            friend_id=friend.id,
            transaction_type="borrow",
            amount=amount,
            description=reason,
            transaction_date=datetime.utcnow(),
        )

        session.add(transaction)
        session.commit()

        await update.message.reply_text(
            f"✅ Recorded: You borrowed ₹{amount} from {friend.friend_name}\n"
            f"Reason: {reason}"
        )


async def lend_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /lend command - Record lent money
    Usage: /lend <amount> <friend_name> <reason>
    """
    if len(context.args) < 3:
        await update.message.reply_text(
            "❌ Usage: /lend &lt;amount&gt; &lt;friend_name&gt; &lt;reason&gt;\n"
            "Example: /lend 500 John Lunch",
            parse_mode="HTML",
        )
        return

    try:
        amount = Decimal(context.args[0])
        friend_name = context.args[1]
        reason = " ".join(context.args[2:])
    except:
        await update.message.reply_text("❌ Invalid amount.")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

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
                "Use /addfriend to add them first."
            )
            return

        transaction = PeerTransaction(
            user_id=db_user.id,
            friend_id=friend.id,
            transaction_type="lend",
            amount=amount,
            description=reason,
            transaction_date=datetime.utcnow(),
        )

        session.add(transaction)
        session.commit()

        await update.message.reply_text(
            f"✅ Recorded: You lent ₹{amount} to {friend.friend_name}\n"
            f"Reason: {reason}"
        )


async def recurring_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /recurring command - View recurring payments/subscriptions with management buttons
    """
    from app.telegram.keyboards import get_recurring_management_keyboard

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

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
                ]
            ]
            await update.message.reply_text(
                "🔄 No subscriptions found.\n\n"
                "Add your first subscription using /addrecurring or the button below:",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
            return

        text = "🔄 <b>Your Subscriptions:</b>\n\n"

        for i, sub in enumerate(subscriptions, 1):
            status_emoji = "✅" if sub.status == "active" else "⏸️"
            sub_text = f"{status_emoji} <b>{i}. {sub.service_name}</b>\n"
            sub_text += f"   ₹{sub.amount:,.0f} / {sub.billing_frequency}\n"
            sub_text += (
                f"   Next billing: {sub.next_billing_date.strftime('%d %b %Y')}\n"
            )

            # Get card info if available
            if sub.credit_card_id:
                card = session.exec(
                    select(CreditCard).where(CreditCard.id == sub.credit_card_id)
                ).first()
                if card:
                    sub_text += f"   💳 {card.card_name} *{card.last_4_digits}\n"

            # Add management buttons
            keyboard = get_recurring_management_keyboard(
                str(sub.id), sub.status == "active"
            )
            await update.message.reply_text(
                sub_text, parse_mode="HTML", reply_markup=keyboard
            )

        # Add "Add New Subscription" button
        keyboard = [
            [
                InlineKeyboardButton(
                    "➕ Add New Subscription", callback_data="recurring_add_new"
                )
            ]
        ]
        await update.message.reply_text(
            "\n💡 Manage subscriptions using the buttons above.",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )


async def export_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /export command - Export all transactions to Excel
    """
    user = update.effective_user

    await update.message.reply_text("📊 Generating your expense report... Please wait.")

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found. Use /start first.")
            return

        try:
            import pandas as pd
            import io
            from datetime import datetime

            # Collect all transactions
            all_data = []

            # 1. Regular transactions
            regular_txns = session.exec(
                select(Transaction)
                .where(
                    Transaction.user_id == db_user.id, Transaction.deleted_at.is_(None)
                )
                .order_by(Transaction.transaction_date.desc())
            ).all()

            for txn in regular_txns:
                category_name = ""
                if txn.category_id:
                    cat = session.get(TransactionCategory, txn.category_id)
                    if cat:
                        category_name = cat.category_name

                card_name = ""
                if txn.credit_card_id:
                    from app.models.credit_card import CreditCard

                    card = session.get(CreditCard, txn.credit_card_id)
                    if card:
                        card_name = f"{card.card_name} (••{card.last_4_digits})"

                all_data.append(
                    {
                        "Date": txn.transaction_date.strftime("%Y-%m-%d"),
                        "Type": "Regular",
                        "Category": category_name or "Uncategorized",
                        "Description": txn.merchant,
                        "Amount": float(txn.amount),
                        "Transaction Type": txn.transaction_type.capitalize(),
                        "Card": card_name,
                        "Source": txn.source,
                        "Status": txn.status,
                    }
                )

            # 2. Split transactions
            splits = session.exec(
                select(ExpenseSplit).where(ExpenseSplit.user_id == db_user.id)
            ).all()

            for split in splits:
                # Find user's share
                user_participant = session.exec(
                    select(SplitParticipant).where(
                        SplitParticipant.expense_split_id == split.id,
                        SplitParticipant.participant_type == "self",
                    )
                ).first()

                if user_participant:
                    all_data.append(
                        {
                            "Date": split.created_at.strftime("%Y-%m-%d"),
                            "Type": "Split",
                            "Category": "Split Expense",
                            "Description": f"My share: {split.description}",
                            "Amount": float(user_participant.share_amount),
                            "Transaction Type": "Debit",
                            "Card": "",
                            "Source": "split",
                            "Status": split.status,
                        }
                    )

            # 3. Peer transactions
            peer_txns = session.exec(
                select(PeerTransaction).where(PeerTransaction.user_id == db_user.id)
            ).all()

            for peer_txn in peer_txns:
                friend = session.get(Friend, peer_txn.friend_id)
                friend_name = friend.friend_name if friend else "Unknown"

                txn_type = "Debit" if peer_txn.transaction_type == "lend" else "Credit"
                description = f"{'Lent to' if peer_txn.transaction_type == 'lend' else 'Borrowed from'} {friend_name}: {peer_txn.description}"

                all_data.append(
                    {
                        "Date": peer_txn.transaction_date.strftime("%Y-%m-%d"),
                        "Type": "Peer",
                        "Category": peer_txn.transaction_type.capitalize(),
                        "Description": description,
                        "Amount": float(peer_txn.amount),
                        "Transaction Type": txn_type,
                        "Card": "",
                        "Source": "peer",
                        "Status": peer_txn.status,
                    }
                )

            # 4. Recurring payments
            from app.models.recurring_payment import RecurringPayment

            recurring_payments = session.exec(
                select(RecurringPayment).where(RecurringPayment.user_id == db_user.id)
            ).all()

            recurring_data = []
            for recurring in recurring_payments:
                card_name = ""
                if recurring.credit_card_id:
                    from app.models.credit_card import CreditCard

                    card = session.get(CreditCard, recurring.credit_card_id)
                    if card:
                        card_name = f"{card.card_name} (••{card.last_4_digits})"

                recurring_data.append(
                    {
                        "Service": recurring.service_name,
                        "Amount": float(recurring.amount),
                        "Frequency": recurring.billing_frequency,
                        "Billing Day": recurring.billing_day,
                        "Next Billing": recurring.next_billing_date.strftime(
                            "%Y-%m-%d"
                        ),
                        "Card": card_name,
                        "Status": recurring.status,
                    }
                )

            if not all_data:
                await update.message.reply_text(
                    "📊 No transactions found to export.\n\n"
                    "Start adding transactions with /add or smart amount entry!"
                )
                return

            # Create Excel file with multiple sheets
            output = io.BytesIO()

            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                # Sheet 1: All Transactions
                df_transactions = pd.DataFrame(all_data)
                df_transactions = df_transactions.sort_values("Date", ascending=False)
                df_transactions.to_excel(
                    writer, sheet_name="All Transactions", index=False
                )

                # Sheet 2: Summary by Category
                df_summary = (
                    df_transactions[df_transactions["Transaction Type"] == "Debit"]
                    .groupby("Category")["Amount"]
                    .sum()
                    .reset_index()
                )
                df_summary = df_summary.sort_values("Amount", ascending=False)
                df_summary.to_excel(writer, sheet_name="Category Summary", index=False)

                # Sheet 3: Monthly Summary
                df_transactions["Month"] = pd.to_datetime(
                    df_transactions["Date"]
                ).dt.strftime("%Y-%m")
                df_monthly = (
                    df_transactions.groupby(["Month", "Transaction Type"])["Amount"]
                    .sum()
                    .reset_index()
                )
                df_monthly = df_monthly.sort_values("Month", ascending=False)
                df_monthly.to_excel(writer, sheet_name="Monthly Summary", index=False)

                # Sheet 4: Recurring Payments
                if recurring_data:
                    df_recurring = pd.DataFrame(recurring_data)
                    df_recurring.to_excel(
                        writer, sheet_name="Subscriptions", index=False
                    )

            output.seek(0)

            # Send file
            filename = f"expense_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

            await update.message.reply_document(
                document=output,
                filename=filename,
                caption=f"📊 <b>Your Expense Report</b>\n\n"
                f"📁 Total Transactions: {len(all_data)}\n"
                f"📅 Generated: {datetime.now().strftime('%d %b %Y %H:%M')}\n\n"
                f"The file contains:\n"
                f"• All Transactions\n"
                f"• Category Summary\n"
                f"• Monthly Summary\n"
                f"• Active Subscriptions",
                parse_mode="HTML",
            )

        except ImportError:
            await update.message.reply_text(
                "❌ Excel export requires pandas and openpyxl libraries.\n\n"
                "Please contact the bot administrator."
            )
        except Exception as e:
            await update.message.reply_text(
                f"❌ Error generating report: {str(e)}\n\n"
                "Please try again later or contact support."
            )


async def split_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /split command - Create expense split with custom amounts
    Usage:
    - Equal split: /split <total> <friend1> <friend2> ... <description>
    - Custom split: /split <total> me:<amount> <friend1>:<amount> <friend2>:<amount> ... <description>
    """
    if len(context.args) < 3:
        await update.message.reply_text(
            "❌ <b>Usage:</b>\n\n"
            "<b>Equal split:</b>\n"
            "/split 600 John Alice Dinner\n\n"
            "<b>Custom split:</b>\n"
            "/split 70 me:10 John:20 Alice:20 Bob:20 Lunch\n\n"
            "Use 'me' to specify your share.",
            parse_mode="HTML",
        )
        return

    try:
        total_amount = Decimal(context.args[0])

        # Check if this is custom split (contains ':')
        is_custom_split = any(":" in arg for arg in context.args[1:-1])

        if is_custom_split:
            # Custom split with amounts
            description = context.args[-1]
            split_args = context.args[1:-1]

            participants_data = []
            user_share = None

            for arg in split_args:
                if ":" not in arg:
                    await update.message.reply_text(
                        "❌ Invalid format. Use name:amount for custom splits.\n"
                        "Example: /split 70 me:10 John:20 Alice:40 Lunch"
                    )
                    return

                name, amount_str = arg.split(":", 1)
                try:
                    share_amount = Decimal(amount_str)
                except:
                    await update.message.reply_text(
                        f"❌ Invalid amount for {name}: {amount_str}"
                    )
                    return

                if name.lower() == "me":
                    user_share = share_amount
                else:
                    participants_data.append((name, share_amount))

            # Verify total matches
            calculated_total = (user_share or Decimal(0)) + sum(
                amt for _, amt in participants_data
            )
            if abs(calculated_total - total_amount) > Decimal("0.01"):
                await update.message.reply_text(
                    f"❌ Split amounts (₹{calculated_total}) don't match total (₹{total_amount})"
                )
                return

            split_method = "unequal"

        else:
            # Equal split
            friend_names = context.args[1:-1]
            description = context.args[-1]

            if not friend_names:
                await update.message.reply_text(
                    "❌ Please specify at least one friend to split with."
                )
                return

            # Calculate equal shares
            total_people = len(friend_names) + 1
            share_amount = total_amount / total_people

            user_share = share_amount
            participants_data = [(name, share_amount) for name in friend_names]
            split_method = "equal"

    except Exception as e:
        await update.message.reply_text(f"❌ Invalid input: {str(e)}")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find all friends and validate
        friends_with_amounts = []
        for friend_name, share_amt in participants_data:
            friend = session.exec(
                select(Friend).where(
                    Friend.user_id == db_user.id,
                    Friend.friend_name.ilike(f"%{friend_name}%"),
                )
            ).first()

            if friend:
                friends_with_amounts.append((friend, share_amt))
            else:
                await update.message.reply_text(
                    f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
                )
                return

        # Create expense split
        split = ExpenseSplit(
            user_id=db_user.id,
            total_amount=total_amount,
            description=description,
            split_method=split_method,
            paid_by_user=True,
        )
        session.add(split)
        session.flush()

        # Add user as participant
        user_participant = SplitParticipant(
            expense_split_id=split.id,
            participant_type="self",
            participant_id=db_user.id,
            participant_name=db_user.first_name or "You",
            share_amount=user_share,
            paid_amount=user_share,  # User paid their share
            status="settled",
        )
        session.add(user_participant)

        # Add friends as participants
        for friend, share_amt in friends_with_amounts:
            participant = SplitParticipant(
                expense_split_id=split.id,
                participant_type="friend",
                participant_id=friend.id,
                participant_name=friend.friend_name,
                share_amount=share_amt,
                paid_amount=Decimal(0),
                status="pending",
            )
            session.add(participant)

        session.commit()

        # Create response
        text = f"✅ <b>Split Created!</b>\n\n"
        text += f"💰 Total: ₹{total_amount}\n"
        text += f"📝 {description}\n"
        text += f"🔧 Method: {split_method.title()}\n\n"
        text += f"<b>Breakdown:</b>\n"
        text += f"• {db_user.first_name} (You): ₹{user_share:.2f} ✅ Paid\n"
        for friend, share_amt in friends_with_amounts:
            text += f"• {friend.friend_name}: ₹{share_amt:.2f} ⏳ Pending\n"
        text += f"\n💡 Use /splits to view all splits\n"
        text += f"Split ID: <code>{split.id}</code>"

        await update.message.reply_text(text, parse_mode="HTML")


async def splits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /splits command - View active expense splits with friend-wise summary
    """
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        splits = session.exec(
            select(ExpenseSplit).where(
                ExpenseSplit.user_id == db_user.id, ExpenseSplit.status == "active"
            )
        ).all()

        if not splits:
            await update.message.reply_text(
                "📊 No active splits found.\n\n"
                "Use /split to create a new expense split."
            )
            return

        # Calculate friend-wise totals (positive = they owe you, negative = you owe them)
        friend_totals = {}
        for split in splits:
            # Get all participants including user
            all_participants = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                )
            ).all()

            # Find user's owed amount in this split
            user_participant = next(
                (p for p in all_participants if p.participant_type == "self"), None
            )

            # Find friend participants (INCLUDE ALL to calculate true net balance)
            friend_participants = [
                p for p in all_participants if p.participant_type == "friend"
            ]

            for p in friend_participants:
                if p.participant_name not in friend_totals:
                    friend_totals[p.participant_name] = Decimal(0)

                # Calculate net: positive = friend owes you, negative = you owe friend
                friend_owed = p.share_amount - p.paid_amount

                # If friend paid more than their share (negative), you owe them
                # If friend paid less than their share (positive), they owe you
                friend_totals[p.participant_name] += friend_owed

        # Create text with split details
        text = "📊 <b>Active Expense Splits:</b>\n\n"

        for split in splits:
            participants = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_type == "friend",
                )
            ).all()

            text += f"💰 ₹{split.total_amount} - {split.description}\n"
            text += f"   Created: {split.created_at.strftime('%d %b %Y')}\n"

            pending_amount = sum(
                p.share_amount - p.paid_amount
                for p in participants
                if p.status != "settled"
            )
            text += f"   Pending: ₹{pending_amount:.2f}\n"

            text += f"   Participants:\n"
            for p in participants:
                status_icon = "✅" if p.status == "settled" else "⏳"
                owed = p.share_amount - p.paid_amount
                text += f"   {status_icon} {p.participant_name}: ₹{owed:.2f}\n"

            text += f"   ID: <code>{split.id}</code>\n\n"

        # Add friend-wise summary with clear direction
        if friend_totals:
            text += "👥 <b>Friend-wise Net Balance:</b>\n"
            has_entries = False
            for friend_name, total in sorted(
                friend_totals.items(), key=lambda x: abs(x[1]), reverse=True
            ):
                if total != 0:  # Only show non-zero balances
                    has_entries = True
                    if total > 0:
                        text += f"• {friend_name} owes you: ₹{total:.2f} 🟢\n"
                    else:
                        text += f"• You owe {friend_name}: ₹{abs(total):.2f} 🔴\n"

            if not has_entries:
                text += "All settled! No pending balances.\n"
            text += "\n"

        text += "💡 Use /settle &lt;split_id&gt; to settle a split\n"
        text += "💡 Use /settlewith &lt;friend&gt; to settle all with a friend"

        # Add inline keyboard for friend-wise actions (only for friends with non-zero balance)
        keyboard = []
        for friend_name, total in sorted(friend_totals.items()):
            if total != 0:  # Only add button if there's a pending balance
                keyboard.append(
                    [
                        InlineKeyboardButton(
                            f"✅ Settle all with {friend_name}",
                            callback_data=f"settlewith_{friend_name}",
                        )
                    ]
                )

        reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None

        await update.message.reply_text(
            text, parse_mode="HTML", reply_markup=reply_markup
        )


async def settle_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /settle command - Settle an expense split
    Usage: /settle <split_id>
    """
    if len(context.args) < 1:
        await update.message.reply_text(
            "❌ Usage: /settle &lt;split_id&gt;\n"
            "Example: /settle 123e4567-e89b-12d3-a456-426614174000\n\n"
            "Use /splits to see your active splits and their IDs.",
            parse_mode="HTML",
        )
        return

    try:
        split_id = uuid.UUID(context.args[0])
    except:
        await update.message.reply_text(
            "❌ Invalid split ID format. Use /splits to see valid IDs."
        )
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find the split
        split = session.exec(
            select(ExpenseSplit).where(
                ExpenseSplit.id == split_id, ExpenseSplit.user_id == db_user.id
            )
        ).first()

        if not split:
            await update.message.reply_text(
                "❌ Split not found or you don't have permission to settle it."
            )
            return

        if split.status == "settled":
            await update.message.reply_text("✅ This split is already settled!")
            return

        # Update all participants to settled
        participants = session.exec(
            select(SplitParticipant).where(
                SplitParticipant.expense_split_id == split.id
            )
        ).all()

        for participant in participants:
            participant.paid_amount = participant.share_amount
            participant.status = "settled"
            session.add(participant)

        # Update split status
        split.status = "settled"
        split.updated_at = datetime.utcnow()
        session.add(split)

        session.commit()

        await update.message.reply_text(
            f"✅ <b>Split Settled!</b>\n\n"
            f"💰 ₹{split.total_amount} - {split.description}\n"
            f"All participants marked as paid.",
            parse_mode="HTML",
        )


async def settlewith_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /settlewith command - Settle all pending splits with a specific friend
    Usage: /settlewith <friend_name>
    """
    if len(context.args) < 1:
        await update.message.reply_text(
            "❌ Usage: /settlewith &lt;friend_name&gt;\n"
            "Example: /settlewith John\n\n"
            "This will mark all pending splits with the friend as settled.",
            parse_mode="HTML",
        )
        return

    friend_name = " ".join(context.args)
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find friend
        friend = session.exec(
            select(Friend).where(
                Friend.user_id == db_user.id,
                Friend.friend_name.ilike(f"%{friend_name}%"),
            )
        ).first()

        if not friend:
            await update.message.reply_text(f"❌ Friend '{friend_name}' not found.")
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
            await update.message.reply_text(
                f"✅ <b>Settled with {friend.friend_name}!</b>\n\n"
                f"💰 Total amount: ₹{total_settled:.2f}\n"
                f"📊 Splits settled: {splits_settled}",
                parse_mode="HTML",
            )
        else:
            await update.message.reply_text(
                f"ℹ️ No pending splits found with {friend.friend_name}."
            )


async def friendpaid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /friendpaid command - Record when a friend paid for you
    Usage: /friendpaid <amount> <friend_name> <description>
    This creates a split where the friend paid and you owe them
    """
    if len(context.args) < 3:
        await update.message.reply_text(
            "❌ Usage: /friendpaid &lt;amount&gt; &lt;friend_name&gt; &lt;description&gt;\n"
            "Example: /friendpaid 150 John Coffee\n\n"
            "This records that your friend paid for you.",
            parse_mode="HTML",
        )
        return

    try:
        amount = Decimal(context.args[0])
        friend_name = context.args[1]
        description = " ".join(context.args[2:])
    except:
        await update.message.reply_text("❌ Invalid amount.")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find friend
        friend = session.exec(
            select(Friend).where(
                Friend.user_id == db_user.id,
                Friend.friend_name.ilike(f"%{friend_name}%"),
            )
        ).first()

        if not friend:
            await update.message.reply_text(
                f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
            )
            return

        # Create expense split where friend paid
        split = ExpenseSplit(
            user_id=db_user.id,
            total_amount=amount,
            description=f"{description} (paid by {friend.friend_name})",
            split_method="unequal",
            paid_by_user=False,  # Friend paid, not user
        )
        session.add(split)
        session.flush()

        # Add user as participant who owes the full amount
        user_participant = SplitParticipant(
            expense_split_id=split.id,
            participant_type="self",
            participant_id=db_user.id,
            participant_name=db_user.first_name or "You",
            share_amount=amount,
            paid_amount=Decimal(0),  # User hasn't paid
            status="pending",
        )
        session.add(user_participant)

        # Add friend as participant who paid (share is 0 since they're not being charged)
        friend_participant = SplitParticipant(
            expense_split_id=split.id,
            participant_type="friend",
            participant_id=friend.id,
            participant_name=friend.friend_name,
            share_amount=Decimal(0),  # Friend doesn't owe anything
            paid_amount=amount,  # Friend paid the full amount
            status="pending",
        )
        session.add(friend_participant)

        session.commit()

        await update.message.reply_text(
            f"✅ <b>Recorded!</b>\n\n"
            f"💰 Amount: ₹{amount}\n"
            f"📝 {description}\n"
            f"👤 Paid by: {friend.friend_name}\n"
            f"💳 You owe: ₹{amount}\n\n"
            f"💡 Use /splits to see all pending amounts\n"
            f"Split ID: <code>{split.id}</code>",
            parse_mode="HTML",
        )


async def recordsettlement_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /recordsettlement command - Record a settlement payment
    Usage: /recordsettlement <amount> <friend> <ipaid|theypaid> [note]
    """
    if len(context.args) < 3:
        await update.message.reply_text(
            "❌ Usage: /recordsettlement &lt;amount&gt; &lt;friend&gt; &lt;ipaid|theypaid&gt; [note]\n"
            "Examples:\n"
            "• /recordsettlement 500 John ipaid Paid cash\n"
            "• /recordsettlement 300 Alice theypaid Received UPI\n\n"
            "This records a settlement payment between you and a friend.",
            parse_mode="HTML",
        )
        return

    try:
        amount = Decimal(context.args[0])
        friend_name = context.args[1]
        direction = context.args[2].lower()
        note = " ".join(context.args[3:]) if len(context.args) > 3 else "Settlement"
    except:
        await update.message.reply_text("❌ Invalid amount.")
        return

    if direction not in ["ipaid", "theypaid"]:
        await update.message.reply_text(
            "❌ Direction must be 'ipaid' or 'theypaid'.\n"
            "Example: /recordsettlement 500 John ipaid"
        )
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find friend
        friend = session.exec(
            select(Friend).where(
                Friend.user_id == db_user.id,
                Friend.friend_name.ilike(f"%{friend_name}%"),
            )
        ).first()

        if not friend:
            await update.message.reply_text(
                f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
            )
            return

        # Create settlement transaction that offsets the balance
        # If "ipaid" (I paid them), I'm repaying a borrow, so record as "lend" to offset
        # If "theypaid" (They paid me), they're repaying a lend, so record as "borrow" to offset
        transaction_type = "lend" if direction == "ipaid" else "borrow"

        peer_transaction = PeerTransaction(
            id=uuid.uuid4(),
            user_id=db_user.id,
            friend_id=friend.id,
            amount=amount,
            transaction_type=transaction_type,
            description=f"Settlement: {note}",
            transaction_date=datetime.utcnow(),
            status="pending",  # Use 'pending' so it affects balance calculation
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        session.add(peer_transaction)
        session.commit()

        direction_text = (
            "💸 You paid them" if direction == "ipaid" else "💰 They paid you"
        )

        await update.message.reply_text(
            f"✅ <b>Settlement Recorded!</b>\n\n"
            f"💰 Amount: ₹{amount}\n"
            f"👤 Friend: {friend.friend_name}\n"
            f"📝 {direction_text}\n"
            f"Note: {note}\n\n"
            f"Use /balances to view updated balances.",
            parse_mode="HTML",
        )


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /search command - Search transactions by merchant, amount, or date range
    Usage: /search <query>
    """
    user = update.effective_user

    if not context.args:
        await update.message.reply_text(
            "🔍 <b>Search Transactions</b>\n\n"
            "Usage:\n"
            "<code>/search &lt;merchant name&gt;</code>\n"
            "<code>/search &lt;amount&gt;</code>\n"
            "<code>/search min:&lt;amount&gt; max:&lt;amount&gt;</code>\n\n"
            "Examples:\n"
            "• <code>/search Starbucks</code>\n"
            "• <code>/search 500</code>\n"
            "• <code>/search min:100 max:1000</code>",
            parse_mode="HTML",
        )
        return

    query_text = " ".join(context.args)

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found. Use /start first.")
            return

        # Parse query
        min_amount = None
        max_amount = None
        merchant_query = query_text

        # Check for amount range
        if "min:" in query_text.lower() or "max:" in query_text.lower():
            parts = query_text.split()
            for part in parts:
                if part.lower().startswith("min:"):
                    try:
                        min_amount = Decimal(part.split(":")[1])
                    except:
                        pass
                elif part.lower().startswith("max:"):
                    try:
                        max_amount = Decimal(part.split(":")[1])
                    except:
                        pass
            merchant_query = None
        else:
            # Check if query is a number
            try:
                exact_amount = Decimal(query_text)
                min_amount = exact_amount
                max_amount = exact_amount
                merchant_query = None
            except:
                # It's a merchant name
                pass

        # Build query
        txn_query = select(Transaction).where(
            Transaction.user_id == db_user.id, Transaction.deleted_at.is_(None)
        )

        if min_amount is not None:
            txn_query = txn_query.where(Transaction.amount >= min_amount)
        if max_amount is not None:
            txn_query = txn_query.where(Transaction.amount <= max_amount)
        if merchant_query:
            txn_query = txn_query.where(
                (Transaction.merchant.ilike(f"%{merchant_query}%"))
                | (Transaction.description.ilike(f"%{merchant_query}%"))
            )

        transactions = session.exec(
            txn_query.order_by(Transaction.transaction_date.desc()).limit(20)
        ).all()

        if not transactions:
            await update.message.reply_text(
                f"🔍 No transactions found for: {query_text}"
            )
            return

        # Format results
        result_text = f"🔍 <b>Search Results ({len(transactions)})</b>\n\n"

        for txn in transactions:
            icon = "🔴" if txn.transaction_type == "debit" else "🟢"
            category = ""
            if txn.category_id:
                cat = session.get(TransactionCategory, txn.category_id)
                if cat:
                    category = f" • {cat.category_name}"

            result_text += (
                f"{icon} <b>₹{txn.amount}</b> at {txn.merchant}\n"
                f"   {txn.transaction_date.strftime('%d %b %Y')}{category}\n"
                f"   ID: <code>{txn.id}</code>\n\n"
            )

        await update.message.reply_text(result_text, parse_mode="HTML")


async def trends_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /trends command - Show spending trends by category over time
    """
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found. Use /start first.")
            return

        # Get last 6 months of data
        from datetime import datetime, timedelta
        from collections import defaultdict

        end_date = datetime.now()
        start_date = end_date - timedelta(days=180)

        # Get all transactions in range
        transactions = session.exec(
            select(Transaction)
            .where(
                Transaction.user_id == db_user.id,
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
                Transaction.transaction_type == "debit",
                Transaction.deleted_at.is_(None),
            )
            .order_by(Transaction.transaction_date.desc())
        ).all()

        if not transactions:
            await update.message.reply_text(
                "📊 No transaction data available for the last 6 months."
            )
            return

        # Group by month and category
        monthly_data = defaultdict(lambda: defaultdict(Decimal))

        for txn in transactions:
            month_key = txn.transaction_date.strftime("%b %Y")

            if txn.category_id:
                category = session.get(TransactionCategory, txn.category_id)
                cat_name = category.category_name if category else "Other"
            else:
                cat_name = "Uncategorized"

            monthly_data[month_key][cat_name] += txn.amount

        # Format output
        result_text = "📈 <b>Spending Trends (Last 6 Months)</b>\n\n"

        # Get sorted months
        sorted_months = sorted(
            monthly_data.keys(), key=lambda x: datetime.strptime(x, "%b %Y")
        )

        for month in sorted_months[-6:]:  # Last 6 months
            categories = monthly_data[month]
            total_month = sum(categories.values())

            result_text += f"<b>{month}</b> - ₹{total_month:,.2f}\n"

            # Top 3 categories for this month
            top_categories = sorted(
                categories.items(), key=lambda x: x[1], reverse=True
            )[:3]
            for cat_name, amount in top_categories:
                percentage = (amount / total_month * 100) if total_month > 0 else 0
                bar = "█" * int(percentage / 10)
                result_text += (
                    f"  {cat_name}: ₹{amount:,.2f} ({percentage:.0f}%) {bar}\n"
                )

            result_text += "\n"

        await update.message.reply_text(result_text, parse_mode="HTML")


async def setbudget_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /setbudget command - Set monthly budget for a category
    Usage: /setbudget <category> <amount>
    """
    user = update.effective_user

    if len(context.args) < 2:
        await update.message.reply_text(
            "💰 <b>Set Budget</b>\n\n"
            "Usage: <code>/setbudget &lt;category&gt; &lt;amount&gt;</code>\n\n"
            "Example: <code>/setbudget Food 10000</code>",
            parse_mode="HTML",
        )
        return

    try:
        amount = Decimal(context.args[-1])
        category_name = " ".join(context.args[:-1])
    except:
        await update.message.reply_text(
            "❌ Invalid amount. Please enter a valid number."
        )
        return

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found. Use /start first.")
            return

        # Find or create category
        category = session.exec(
            select(TransactionCategory).where(
                TransactionCategory.user_id == db_user.id,
                TransactionCategory.category_name == category_name,
            )
        ).first()

        if not category:
            # Create new category
            category = TransactionCategory(
                user_id=db_user.id, category_name=category_name, budget_limit=amount
            )
            session.add(category)
        else:
            # Update existing
            category.budget_limit = amount
            session.add(category)

        session.commit()

        await update.message.reply_text(
            f"✅ Budget set successfully!\n\n"
            f"Category: {category_name}\n"
            f"Monthly Budget: ₹{amount:,.2f}\n\n"
            f"Use /budgetstatus to track your spending."
        )


async def budgetstatus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /budgetstatus command - Show budget vs actual spending for current month
    """
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found. Use /start first.")
            return

        # Get categories with budgets
        categories = session.exec(
            select(TransactionCategory).where(
                TransactionCategory.user_id == db_user.id,
                TransactionCategory.budget_limit.isnot(None),
            )
        ).all()

        if not categories:
            await update.message.reply_text(
                "💰 No budgets set yet.\n\n"
                "Use <code>/setbudget &lt;category&gt; &lt;amount&gt;</code> to set a budget.",
                parse_mode="HTML",
            )
            return

        # Get current month spending
        from datetime import datetime

        start_of_month = datetime.now().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        result_text = (
            f"💰 <b>Budget Status - {datetime.now().strftime('%B %Y')}</b>\n\n"
        )

        for category in categories:
            # Get spending for this category this month
            spent = session.exec(
                select(func.sum(Transaction.amount)).where(
                    Transaction.user_id == db_user.id,
                    Transaction.category_id == category.id,
                    Transaction.transaction_type == "debit",
                    Transaction.transaction_date >= start_of_month,
                    Transaction.deleted_at.is_(None),
                )
            ).first() or Decimal(0)

            budget = category.budget_limit
            percentage = (spent / budget * 100) if budget > 0 else 0
            remaining = budget - spent

            # Status indicator
            if percentage >= 100:
                status = "🔴 Over Budget"
            elif percentage >= 80:
                status = "🟠 Warning"
            elif percentage >= 50:
                status = "🟡 On Track"
            else:
                status = "🟢 Good"

            # Progress bar
            bar_filled = int(percentage / 10)
            bar = "█" * min(bar_filled, 10) + "░" * max(0, 10 - bar_filled)

            result_text += (
                f"<b>{category.category_name}</b> {status}\n"
                f"₹{spent:,.2f} / ₹{budget:,.2f} ({percentage:.0f}%)\n"
                f"{bar}\n"
                f"Remaining: ₹{remaining:,.2f}\n\n"
            )

        await update.message.reply_text(result_text, parse_mode="HTML")


async def cardusage_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /cardusage command - Show card utilization and limits
    """
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found. Use /start first.")
            return

        # Get all cards
        cards = session.exec(
            select(CreditCard).where(
                CreditCard.user_id == db_user.id, CreditCard.is_active == True
            )
        ).all()

        if not cards:
            await update.message.reply_text(
                "💳 No cards found.\n\n"
                "Use <code>/addcard</code> to add a card.",
                parse_mode="HTML",
            )
            return

        # Get current month spending per card
        from datetime import datetime

        start_of_month = datetime.now().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        result_text = f"💳 <b>Card Usage - {datetime.now().strftime('%B %Y')}</b>\n\n"

        for card in cards:
            # Get spending for this card this month
            spent = session.exec(
                select(func.sum(Transaction.amount)).where(
                    Transaction.user_id == db_user.id,
                    Transaction.credit_card_id == card.id,
                    Transaction.transaction_type == "debit",
                    Transaction.transaction_date >= start_of_month,
                    Transaction.deleted_at.is_(None),
                )
            ).first() or Decimal(0)

            result_text += f"<b>{card.card_name}</b> (••{card.last_4_digits})\n"

            if card.monthly_limit:
                percentage = (
                    (spent / card.monthly_limit * 100) if card.monthly_limit > 0 else 0
                )
                remaining = card.monthly_limit - spent

                # Status
                if percentage >= 90:
                    status = "🔴 High Usage"
                elif percentage >= 70:
                    status = "🟠 Moderate"
                else:
                    status = "🟢 Good"

                bar_filled = int(percentage / 10)
                bar = "█" * min(bar_filled, 10) + "░" * max(0, 10 - bar_filled)

                result_text += (
                    f"Spent: ₹{spent:,.2f} / ₹{card.monthly_limit:,.2f} ({percentage:.0f}%) {status}\n"
                    f"{bar}\n"
                    f"Available: ₹{remaining:,.2f}\n\n"
                )
            else:
                result_text += f"Spent: ₹{spent:,.2f}\n" "No limit set\n\n"

        await update.message.reply_text(result_text, parse_mode="HTML")


async def addpast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /addpast command - Add transaction with past date
    Usage: /addpast <date> <amount> <merchant> <description>
    Date format: YYYY-MM-DD or DD-MM-YYYY or DD/MM/YYYY
    """
    if len(context.args) < 4:
        await update.message.reply_text(
            "❌ <b>Usage:</b> /addpast &lt;date&gt; &lt;amount&gt; &lt;merchant&gt; &lt;description&gt;\n\n"
            "<b>Examples:</b>\n"
            "/addpast 2025-12-31 50000 Company Salary\n"
            "/addpast 01-01-2026 500 Starbucks Coffee\n"
            "/addpast 03/01/2026 2000 BigBasket Groceries\n\n"
            "<b>Supported date formats:</b>\n"
            "• YYYY-MM-DD (2026-01-05)\n"
            "• DD-MM-YYYY (05-01-2026)\n"
            "• DD/MM/YYYY (05/01/2026)",
            parse_mode="HTML",
        )
        return

    date_str = context.args[0]
    
    # Parse date from various formats
    transaction_date = None
    for fmt in ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"]:
        try:
            transaction_date = datetime.strptime(date_str, fmt)
            break
        except ValueError:
            continue
    
    if not transaction_date:
        await update.message.reply_text(
            f"❌ Invalid date format: {date_str}\n\n"
            "Please use one of these formats:\n"
            "• YYYY-MM-DD (2026-01-05)\n"
            "• DD-MM-YYYY (05-01-2026)\n"
            "• DD/MM/YYYY (05/01/2026)"
        )
        return

    try:
        amount = Decimal(context.args[1])
        merchant = context.args[2]
        description = " ".join(context.args[3:])
    except:
        await update.message.reply_text("❌ Invalid amount format.")
        return

    user = update.effective_user

    # Store transaction data in context for category selection
    context.user_data["pending_past_transaction"] = {
        "amount": float(amount),
        "merchant": merchant,
        "description": description,
        "transaction_date": transaction_date,
    }

    # Show category selection
    keyboard = get_category_keyboard()
    await update.message.reply_text(
        f"📅 <b>Adding Past Transaction</b>\n\n"
        f"Date: {transaction_date.strftime('%d %b %Y')}\n"
        f"Amount: ₹{amount}\n"
        f"Merchant: {merchant}\n"
        f"Description: {description}\n\n"
        "Select a category:",
        reply_markup=keyboard,
        parse_mode="HTML",
    )


async def splitpast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /splitpast command - Create expense split with past date
    Usage: /splitpast <date> <total> <friend1> <friend2> ... <description>
    Or: /splitpast <date> <total> me:<amount> <friend1>:<amount> ... <description>
    """
    if len(context.args) < 4:
        await update.message.reply_text(
            "❌ <b>Usage:</b>\n\n"
            "<b>Equal split:</b>\n"
            "/splitpast 2026-01-03 600 John Alice Dinner\n\n"
            "<b>Custom split:</b>\n"
            "/splitpast 03-01-2026 70 me:10 John:20 Alice:20 Bob:20 Lunch\n\n"
            "<b>Date formats:</b>\n"
            "• YYYY-MM-DD (2026-01-05)\n"
            "• DD-MM-YYYY (05-01-2026)\n"
            "• DD/MM/YYYY (05/01/2026)",
            parse_mode="HTML",
        )
        return

    date_str = context.args[0]
    
    # Parse date
    transaction_date = None
    for fmt in ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"]:
        try:
            transaction_date = datetime.strptime(date_str, fmt)
            break
        except ValueError:
            continue
    
    if not transaction_date:
        await update.message.reply_text(
            f"❌ Invalid date format: {date_str}\n\n"
            "Please use: YYYY-MM-DD, DD-MM-YYYY, or DD/MM/YYYY"
        )
        return

    try:
        total_amount = Decimal(context.args[1])

        # Check if this is custom split (contains ':')
        is_custom_split = any(":" in arg for arg in context.args[2:-1])

        if is_custom_split:
            # Custom split with amounts
            description = context.args[-1]
            split_args = context.args[2:-1]

            participants_data = []
            user_share = None

            for arg in split_args:
                if ":" not in arg:
                    await update.message.reply_text(
                        "❌ Invalid format. Use name:amount for custom splits.\n"
                        "Example: /splitpast 2026-01-03 70 me:10 John:20 Alice:40 Lunch"
                    )
                    return

                name, amount_str = arg.split(":", 1)
                try:
                    share_amount = Decimal(amount_str)
                except:
                    await update.message.reply_text(
                        f"❌ Invalid amount for {name}: {amount_str}"
                    )
                    return

                if name.lower() == "me":
                    user_share = share_amount
                else:
                    participants_data.append((name, share_amount))

            # Verify total matches
            calculated_total = (user_share or Decimal(0)) + sum(
                amt for _, amt in participants_data
            )
            if abs(calculated_total - total_amount) > Decimal("0.01"):
                await update.message.reply_text(
                    f"❌ Split amounts (₹{calculated_total}) don't match total (₹{total_amount})"
                )
                return

            split_method = "unequal"

        else:
            # Equal split
            friend_names = context.args[2:-1]
            description = context.args[-1]

            if not friend_names:
                await update.message.reply_text(
                    "❌ Please specify at least one friend to split with."
                )
                return

            # Calculate equal shares
            total_people = len(friend_names) + 1
            share_amount = total_amount / total_people

            user_share = share_amount
            participants_data = [(name, share_amount) for name in friend_names]
            split_method = "equal"

    except Exception as e:
        await update.message.reply_text(f"❌ Invalid input: {str(e)}")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Create expense split with past date
        split = ExpenseSplit(
            user_id=db_user.id,
            total_amount=total_amount,
            description=description,
            split_method=split_method,
            paid_by_user=True,
            created_at=transaction_date,  # Set past date
        )
        session.add(split)
        session.flush()

        # Add user as participant
        user_participant = SplitParticipant(
            expense_split_id=split.id,
            participant_type="self",
            participant_id=db_user.id,
            participant_name=db_user.first_name or "You",
            share_amount=user_share,
            paid_amount=total_amount,
            status="settled" if user_share == 0 else "pending",
        )
        session.add(user_participant)

        # Add other participants
        for friend_name, share_amt in participants_data:
            # Try to find friend
            friend = session.exec(
                select(Friend).where(
                    Friend.user_id == db_user.id,
                    Friend.friend_name.ilike(f"%{friend_name}%"),
                )
            ).first()

            if friend:
                participant = SplitParticipant(
                    expense_split_id=split.id,
                    participant_type="friend",
                    participant_id=friend.id,
                    participant_name=friend.friend_name,
                    share_amount=share_amt,
                    paid_amount=Decimal(0),
                    status="pending",
                )
            else:
                # Create as unknown friend
                participant = SplitParticipant(
                    expense_split_id=split.id,
                    participant_type="unknown",
                    participant_name=friend_name,
                    share_amount=share_amt,
                    paid_amount=Decimal(0),
                    status="pending",
                )

            session.add(participant)

        session.commit()

        await update.message.reply_text(
            f"✅ <b>Past Split Created!</b>\n\n"
            f"📅 Date: {transaction_date.strftime('%d %b %Y')}\n"
            f"💰 Total: ₹{total_amount}\n"
            f"📝 {description}\n"
            f"👤 Your share: ₹{user_share}\n\n"
            f"Split with:\n" + "\n".join([
                f"• {name}: ₹{amt}" for name, amt in participants_data
            ]),
            parse_mode="HTML",
        )


async def friendpaidpast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /friendpaidpast command - Record when a friend paid for you in the past
    Usage: /friendpaidpast <date> <amount> <friend_name> <description>
    """
    if len(context.args) < 4:
        await update.message.reply_text(
            "❌ <b>Usage:</b> /friendpaidpast &lt;date&gt; &lt;amount&gt; &lt;friend_name&gt; &lt;description&gt;\n\n"
            "<b>Examples:</b>\n"
            "/friendpaidpast 2026-01-03 150 John Coffee\n"
            "/friendpaidpast 03-01-2026 500 Alice Lunch\n\n"
            "<b>Date formats:</b>\n"
            "• YYYY-MM-DD (2026-01-05)\n"
            "• DD-MM-YYYY (05-01-2026)\n"
            "• DD/MM/YYYY (05/01/2026)",
            parse_mode="HTML",
        )
        return

    date_str = context.args[0]
    
    # Parse date
    transaction_date = None
    for fmt in ["%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"]:
        try:
            transaction_date = datetime.strptime(date_str, fmt)
            break
        except ValueError:
            continue
    
    if not transaction_date:
        await update.message.reply_text(
            f"❌ Invalid date format: {date_str}\n\n"
            "Please use: YYYY-MM-DD, DD-MM-YYYY, or DD/MM/YYYY"
        )
        return

    try:
        amount = Decimal(context.args[1])
        friend_name = context.args[2]
        description = " ".join(context.args[3:])
    except:
        await update.message.reply_text("❌ Invalid amount.")
        return

    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Find friend
        friend = session.exec(
            select(Friend).where(
                Friend.user_id == db_user.id,
                Friend.friend_name.ilike(f"%{friend_name}%"),
            )
        ).first()

        if not friend:
            await update.message.reply_text(
                f"❌ Friend '{friend_name}' not found. Use /addfriend to add them first."
            )
            return

        # Create expense split where friend paid with past date
        split = ExpenseSplit(
            user_id=db_user.id,
            total_amount=amount,
            description=f"{description} (paid by {friend.friend_name})",
            split_method="unequal",
            paid_by_user=False,
            created_at=transaction_date,  # Set past date
        )
        session.add(split)
        session.flush()

        # Add user as participant who owes the full amount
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

        # Add friend as participant who paid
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
            f"📅 Date: {transaction_date.strftime('%d %b %Y')}\n"
            f"💰 Amount: ₹{amount}\n"
            f"📝 {description}\n"
            f"👤 Paid by: {friend.friend_name}\n\n"
            f"💡 You owe ₹{amount} to {friend.friend_name}",
            parse_mode="HTML",
        )
