"""
Simple commands for transfers, wallets, and flexible recurring payments
"""

from telegram import Update
from telegram.ext import ContextTypes
from sqlmodel import Session, select
from datetime import datetime, date
from decimal import Decimal
import uuid

from app.database import engine
from app.models.user import User
from app.models.transfer import AccountTransfer
from app.models.wallet import Wallet, WalletTransaction
from app.models.transaction import Transaction


# ========== ACCOUNT TRANSFERS ==========


async def transfer_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Add account transfer: /transfer <amount> <from> <to> <description>"""
    user = update.effective_user

    if not context.args or len(context.args) < 4:
        await update.message.reply_text(
            "📤 <b>Record Account Transfer</b>\n\n"
            "<b>Usage:</b>\n"
            "<code>/transfer &lt;amount&gt; &lt;from_account&gt; &lt;to_account&gt; &lt;description&gt;</code>\n\n"
            "<b>Examples:</b>\n"
            "• <code>/transfer 10000 HDFC-Savings ICICI-CC Card Payment</code>\n"
            "• <code>/transfer 5000 Cash Paytm Wallet Load</code>\n"
            "• <code>/transfer 20000 ICICI SBI-FD Investment</code>\n\n"
            "This records a transfer between your own accounts.\n"
            "It will NOT count as spending in your analytics.",
            parse_mode="HTML",
        )
        return

    try:
        amount = Decimal(context.args[0])
        from_account = context.args[1]
        to_account = context.args[2]
        description = " ".join(context.args[3:])

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if not db_user:
                await update.message.reply_text("❌ User not found.")
                return

            # Create transfer record
            transfer = AccountTransfer(
                user_id=db_user.id,
                from_account=from_account,
                to_account=to_account,
                amount=amount,
                transfer_date=date.today(),
                transfer_mode="other",
                purpose=description,
                status="completed",
            )
            session.add(transfer)
            session.flush()

            # Create two transactions (both excluded from spending)
            # Debit from source
            txn_from = Transaction(
                user_id=db_user.id,
                amount=amount,
                merchant=f"Transfer to {to_account}",
                transaction_type="debit",
                transaction_date=datetime.now(),
                description=description,
                source="manual",
                exclude_from_spending=True,
                transaction_subtype="transfer",
                linked_transfer_id=transfer.id,
            )
            session.add(txn_from)
            session.flush()

            # Credit to destination
            txn_to = Transaction(
                user_id=db_user.id,
                amount=amount,
                merchant=f"Transfer from {from_account}",
                transaction_type="credit",
                transaction_date=datetime.now(),
                description=description,
                source="manual",
                exclude_from_spending=True,
                transaction_subtype="transfer",
                linked_transfer_id=transfer.id,
            )
            session.add(txn_to)

            # Link transactions to transfer
            transfer.from_transaction_id = txn_from.id
            transfer.to_transaction_id = txn_to.id

            session.commit()

            await update.message.reply_text(
                "✅ <b>Transfer Recorded!</b>\n\n"
                f"💸 Amount: ₹{amount:,.2f}\n"
                f"📤 From: {from_account}\n"
                f"📥 To: {to_account}\n"
                f"📝 {description}\n\n"
                "This transfer is excluded from spending analytics.",
                parse_mode="HTML",
            )

    except (ValueError, IndexError) as e:
        await update.message.reply_text(
            f"❌ Invalid format. Please use:\n"
            f"<code>/transfer &lt;amount&gt; &lt;from&gt; &lt;to&gt; &lt;description&gt;</code>",
            parse_mode="HTML",
        )


# ========== WALLET MANAGEMENT ==========


async def wallet_add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Add a wallet: /addwallet <name> <type>"""
    user = update.effective_user

    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "💰 <b>Add Digital Wallet</b>\n\n"
            "<b>Usage:</b> <code>/addwallet &lt;name&gt; &lt;type&gt;</code>\n\n"
            "<b>Examples:</b>\n"
            "• <code>/addwallet MyPaytm paytm</code>\n"
            "• <code>/addwallet PhonePe phonepe</code>\n"
            "• <code>/addwallet GooglePay gpay</code>\n\n"
            "<b>Types:</b> paytm, phonepe, gpay, amazonpay, other",
            parse_mode="HTML",
        )
        return

    wallet_name = context.args[0]
    wallet_type = context.args[1].lower()

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text("❌ User not found.")
            return

        wallet = Wallet(
            user_id=db_user.id,
            wallet_name=wallet_name,
            wallet_type=wallet_type,
            current_balance=Decimal("0.00"),
            track_balance=True,
            is_active=True,
        )
        session.add(wallet)
        session.commit()

        await update.message.reply_text(
            f"✅ Wallet added: <b>{wallet_name}</b> ({wallet_type})\n\n"
            f"Use /walletload to add money\n"
            f"Use /wallets to view all wallets",
            parse_mode="HTML",
        )


async def wallet_load_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Load money to wallet: /walletload <wallet> <amount> <from>"""
    user = update.effective_user

    if not context.args or len(context.args) < 3:
        await update.message.reply_text(
            "💵 <b>Load Wallet</b>\n\n"
            "<b>Usage:</b> <code>/walletload &lt;wallet&gt; &lt;amount&gt; &lt;source&gt;</code>\n\n"
            "<b>Examples:</b>\n"
            "• <code>/walletload MyPaytm 1000 HDFC-Debit</code>\n"
            "• <code>/walletload PhonePe 500 UPI</code>",
            parse_mode="HTML",
        )
        return

    try:
        wallet_name = context.args[0]
        amount = Decimal(context.args[1])
        source = " ".join(context.args[2:])

        with Session(engine) as session:
            db_user = session.exec(
                select(User).where(User.telegram_id == user.id)
            ).first()

            if not db_user:
                await update.message.reply_text("❌ User not found.")
                return

            # Find wallet
            wallet = session.exec(
                select(Wallet).where(
                    Wallet.user_id == db_user.id, Wallet.wallet_name == wallet_name
                )
            ).first()

            if not wallet:
                await update.message.reply_text(f"❌ Wallet '{wallet_name}' not found.")
                return

            # Create wallet transaction (excluded from spending)
            balance_before = wallet.current_balance
            wallet.current_balance += amount

            wallet_txn = WalletTransaction(
                wallet_id=wallet.id,
                transaction_type="load",
                amount=amount,
                transaction_date=datetime.now(),
                balance_before=balance_before,
                balance_after=wallet.current_balance,
                description=f"Loaded from {source}",
                source="manual",
                exclude_from_spending=True,
            )
            session.add(wallet_txn)
            session.commit()

            await update.message.reply_text(
                f"✅ <b>Wallet Loaded!</b>\n\n"
                f"💰 {wallet_name}\n"
                f"➕ Loaded: ₹{amount:,.2f}\n"
                f"💵 New Balance: ₹{wallet.current_balance:,.2f}\n"
                f"📤 From: {source}\n\n"
                f"This wallet load is excluded from spending analytics.",
                parse_mode="HTML",
            )

    except (ValueError, IndexError):
        await update.message.reply_text(
            "❌ Invalid format. Please use:\n"
            "<code>/walletload &lt;wallet&gt; &lt;amount&gt; &lt;source&gt;</code>",
            parse_mode="HTML",
        )


# ========== VIEW WALLETS ==========


async def wallets_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display all wallets with current balances"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Get all wallets for user
        wallets = session.exec(
            select(Wallet)
            .where(Wallet.user_id == db_user.id)
            .order_by(Wallet.wallet_name)
        ).all()

        if not wallets:
            await update.message.reply_text(
                "📋 <b>Your Wallets</b>\n\n"
                "You don't have any wallets tracked yet.\n\n"
                "Use /addwallet to add a new wallet.",
                parse_mode="HTML",
            )
            return

        # Categorize wallets
        active_wallets = [w for w in wallets if w.is_active]
        inactive_wallets = [w for w in wallets if not w.is_active]

        message = "💰 <b>Your Digital Wallets</b>\n\n"

        # Active wallets
        if active_wallets:
            message += "📌 <b>Active Wallets:</b>\n\n"
            for wallet in active_wallets:
                # Get wallet emoji based on type
                emoji_map = {
                    "paytm": "🟦",
                    "phonepe": "🟪",
                    "gpay": "🟢",
                    "amazonpay": "🟠",
                    "other": "💳",
                }
                emoji = emoji_map.get(wallet.wallet_type, "💳")

                message += f"{emoji} <b>{wallet.wallet_name}</b>\n"
                message += f"💵 Balance: ₹{wallet.current_balance:,.2f}\n"
                message += f"📱 Type: {wallet.wallet_type.title()}\n"

                if wallet.wallet_number:
                    message += f"📞 Number: {wallet.wallet_number}\n"

                # Get recent transactions count
                txn_count = session.exec(
                    select(WalletTransaction).where(
                        WalletTransaction.wallet_id == wallet.id
                    )
                ).all()
                message += f"📊 Transactions: {len(txn_count)}\n"

                message += "\n"

        # Inactive wallets
        if inactive_wallets:
            message += "⏸ <b>Inactive Wallets:</b>\n\n"
            for wallet in inactive_wallets:
                message += f"  {wallet.wallet_name} - ₹{wallet.current_balance:,.2f}\n"
            message += "\n"

        # Summary
        total_balance = sum(w.current_balance for w in active_wallets)

        if active_wallets:
            message += f"📊 <b>Total Balance: ₹{total_balance:,.2f}</b>\n"

        message += "\n💡 Use /walletload to add money to a wallet"

        await update.message.reply_text(message, parse_mode="HTML")
