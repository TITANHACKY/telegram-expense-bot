"""
Loan management conversation handlers with interactive flow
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
from datetime import datetime, date
from decimal import Decimal
import uuid

from app.database import engine
from app.models.user import User
from app.models.loan import LoanAccount, LoanRepayment
from app.models.transaction import Transaction

# Conversation states
(
    LOAN_NAME,
    LOAN_TYPE,
    LOAN_LENDER,
    LOAN_AMOUNT,
    LOAN_INTEREST,
    LOAN_TENURE,
    LOAN_DATE,
    LOAN_CONFIRM,
    REPAY_SELECT_LOAN,
    REPAY_AMOUNT,
    REPAY_DATE,
    REPAY_MODE,
    REPAY_CONFIRM,
) = range(13)


# ========== ADD NEW LOAN ==========


async def loan_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start loan creation conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        context.user_data["db_user_id"] = str(db_user.id)
        context.user_data["loan_data"] = {}

    await update.message.reply_text(
        "💳 <b>Add New Loan</b>\n\n"
        "Let's set up your loan tracking.\n\n"
        "First, give this loan a name or description:\n"
        "Example: <i>HDFC Debit Card Loan</i> or <i>Personal Loan from Bank</i>\n\n"
        "Or /cancel to stop",
        parse_mode="HTML",
    )
    return LOAN_NAME


async def loan_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle loan name input"""
    loan_name = update.message.text.strip()

    if len(loan_name) < 3:
        await update.message.reply_text(
            "❌ Loan name must be at least 3 characters. Please try again:"
        )
        return LOAN_NAME

    context.user_data["loan_data"]["loan_name"] = loan_name

    # Ask for loan type
    keyboard = [
        [
            InlineKeyboardButton(
                "💳 Debit Card Loan", callback_data="loantype_debit_card"
            )
        ],
        [InlineKeyboardButton("🏦 Personal Loan", callback_data="loantype_personal")],
        [InlineKeyboardButton("💼 Business Loan", callback_data="loantype_business")],
        [InlineKeyboardButton("🔖 Other", callback_data="loantype_other")],
        [InlineKeyboardButton("❌ Cancel", callback_data="loan_cancel")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"✅ Loan: <b>{loan_name}</b>\n\n" "What type of loan is this?",
        reply_markup=reply_markup,
        parse_mode="HTML",
    )
    return LOAN_TYPE


async def loan_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle loan type selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "loan_cancel":
        await query.edit_message_text("❌ Loan creation cancelled.")
        return ConversationHandler.END

    loan_type = query.data.replace("loantype_", "")
    context.user_data["loan_data"]["loan_type"] = loan_type

    type_display = {
        "debit_card": "💳 Debit Card Loan",
        "personal": "🏦 Personal Loan",
        "business": "💼 Business Loan",
        "other": "🔖 Other",
    }

    await query.edit_message_text(
        f"✅ Type: {type_display.get(loan_type, loan_type)}\n\n"
        "Who is the lender (bank or institution name)?\n"
        "Example: <i>HDFC Bank</i>, <i>ICICI Bank</i>, <i>Friend</i>",
        parse_mode="HTML",
    )
    return LOAN_LENDER


async def loan_lender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle lender name input"""
    lender = update.message.text.strip()

    if len(lender) < 2:
        await update.message.reply_text(
            "❌ Lender name must be at least 2 characters. Please try again:"
        )
        return LOAN_LENDER

    context.user_data["loan_data"]["lender"] = lender

    await update.message.reply_text(
        f"✅ Lender: <b>{lender}</b>\n\n"
        "What's the total loan amount (principal)?\n"
        "Example: <code>50000</code>",
        parse_mode="HTML",
    )
    return LOAN_AMOUNT


async def loan_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle loan amount input"""
    try:
        amount = Decimal(update.message.text.strip())
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive. Try again:")
            return LOAN_AMOUNT

        context.user_data["loan_data"]["principal_amount"] = amount

        # Ask for interest rate (optional)
        keyboard = [
            [
                InlineKeyboardButton(
                    "📝 Enter Interest Rate", callback_data="loan_with_interest"
                )
            ],
            [
                InlineKeyboardButton(
                    "⏭️ Skip (No Interest)", callback_data="loan_no_interest"
                )
            ],
            [InlineKeyboardButton("❌ Cancel", callback_data="loan_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ Amount: ₹{amount:,.2f}\n\n" "Does this loan have an interest rate?",
            reply_markup=reply_markup,
        )
        return LOAN_INTEREST

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid amount. Please enter a number:")
        return LOAN_AMOUNT


async def loan_interest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle interest rate input or skip"""
    query = update.callback_query

    if query:
        await query.answer()

        if query.data == "loan_cancel":
            await query.edit_message_text("❌ Loan creation cancelled.")
            return ConversationHandler.END

        if query.data == "loan_no_interest":
            context.user_data["loan_data"]["interest_rate"] = None
            context.user_data["loan_data"]["tenure_months"] = None

            await query.edit_message_text(
                "⏭️ No interest rate\n\n"
                "When was the loan disbursed (date)?\n"
                "Format: <code>DD/MM/YYYY</code> or <code>YYYY-MM-DD</code>\n"
                "Example: <code>15/12/2025</code>",
                parse_mode="HTML",
            )
            return LOAN_DATE

        if query.data == "loan_with_interest":
            await query.edit_message_text(
                "What's the annual interest rate (%)?\n"
                "Example: <code>12.5</code> for 12.5% per annum",
                parse_mode="HTML",
            )
            return LOAN_INTEREST

    # Handle text input for interest rate
    try:
        interest_rate = Decimal(update.message.text.strip())
        if interest_rate < 0 or interest_rate > 100:
            await update.message.reply_text(
                "❌ Interest rate must be between 0 and 100. Try again:"
            )
            return LOAN_INTEREST

        context.user_data["loan_data"]["interest_rate"] = interest_rate

        await update.message.reply_text(
            f"✅ Interest: {interest_rate}% per annum\n\n"
            "What's the loan tenure in months?\n"
            "Example: <code>24</code> for 2 years, <code>60</code> for 5 years",
            parse_mode="HTML",
        )
        return LOAN_TENURE

    except (ValueError, Exception):
        await update.message.reply_text(
            "❌ Invalid interest rate. Please enter a number:"
        )
        return LOAN_INTEREST


async def loan_tenure(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle loan tenure input"""
    try:
        tenure_months = int(update.message.text.strip())
        if tenure_months <= 0:
            await update.message.reply_text("❌ Tenure must be positive. Try again:")
            return LOAN_TENURE

        context.user_data["loan_data"]["tenure_months"] = tenure_months
        years = tenure_months / 12

        await update.message.reply_text(
            f"✅ Tenure: {tenure_months} months ({years:.1f} years)\n\n"
            "When was the loan disbursed (date)?\n"
            "Format: <code>DD/MM/YYYY</code> or <code>YYYY-MM-DD</code>\n"
            "Example: <code>15/12/2025</code>",
            parse_mode="HTML",
        )
        return LOAN_DATE

    except (ValueError, Exception):
        await update.message.reply_text(
            "❌ Invalid tenure. Please enter number of months:"
        )
        return LOAN_TENURE


async def loan_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle disbursement date input"""
    date_text = update.message.text.strip()

    try:
        # Try different date formats
        disbursement_date = None
        for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"]:
            try:
                disbursement_date = datetime.strptime(date_text, fmt).date()
                break
            except ValueError:
                continue

        if not disbursement_date:
            raise ValueError("Invalid date format")

        if disbursement_date > date.today():
            await update.message.reply_text(
                "❌ Disbursement date cannot be in the future. Try again:"
            )
            return LOAN_DATE

        context.user_data["loan_data"]["disbursement_date"] = disbursement_date

        # Show confirmation summary
        loan_data = context.user_data["loan_data"]

        type_display = {
            "debit_card": "💳 Debit Card Loan",
            "personal": "🏦 Personal Loan",
            "business": "💼 Business Loan",
            "other": "🔖 Other",
        }

        interest_display = (
            f"{loan_data['interest_rate']}% per annum"
            if loan_data.get("interest_rate")
            else "No interest"
        )

        summary = (
            "📋 <b>Loan Summary</b>\n\n"
            f"<b>Name:</b> {loan_data['loan_name']}\n"
            f"<b>Type:</b> {type_display.get(loan_data['loan_type'], loan_data['loan_type'])}\n"
            f"<b>Lender:</b> {loan_data['lender']}\n"
            f"<b>Amount:</b> ₹{loan_data['principal_amount']:,.2f}\n"
            f"<b>Interest:</b> {interest_display}\n"
            f"<b>Disbursed:</b> {disbursement_date.strftime('%d %b %Y')}\n\n"
            "Is this correct?"
        )

        keyboard = [
            [
                InlineKeyboardButton("✅ Confirm & Save", callback_data="loan_confirm"),
                InlineKeyboardButton("❌ Cancel", callback_data="loan_cancel"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            summary, reply_markup=reply_markup, parse_mode="HTML"
        )
        return LOAN_CONFIRM

    except Exception as e:
        await update.message.reply_text(
            "❌ Invalid date format. Please use DD/MM/YYYY or YYYY-MM-DD:"
        )
        return LOAN_DATE


async def loan_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Save loan to database"""
    query = update.callback_query
    await query.answer()

    if query.data == "loan_cancel":
        await query.edit_message_text("❌ Loan creation cancelled.")
        return ConversationHandler.END

    # Save to database
    db_user_id = uuid.UUID(context.user_data["db_user_id"])
    loan_data = context.user_data["loan_data"]

    try:
        with Session(engine) as session:
            new_loan = LoanAccount(
                user_id=db_user_id,
                loan_name=loan_data["loan_name"],
                loan_type=loan_data["loan_type"],
                lender=loan_data["lender"],
                principal_amount=loan_data["principal_amount"],
                interest_rate=loan_data.get("interest_rate"),
                tenure_months=loan_data.get("tenure_months"),
                disbursement_date=loan_data["disbursement_date"],
                remaining_balance=loan_data["principal_amount"],
                status="active",
            )
            session.add(new_loan)
            session.commit()
            session.refresh(new_loan)

            await query.edit_message_text(
                "✅ <b>Loan Added Successfully!</b>\n\n"
                f"📋 {loan_data['loan_name']}\n"
                f"💰 Principal: ₹{loan_data['principal_amount']:,.2f}\n"
                f"💳 {loan_data['lender']}\n\n"
                "Use /loanpay to record a repayment\n"
                "Use /loans to view all loans",
                parse_mode="HTML",
            )

    except Exception as e:
        await query.edit_message_text(
            f"❌ Error saving loan: {str(e)}\n\nPlease try again with /addloan"
        )

    return ConversationHandler.END


# ========== LOAN REPAYMENT ==========


async def loan_repay_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start loan repayment conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        # Get active loans
        loans = session.exec(
            select(LoanAccount).where(
                LoanAccount.user_id == db_user.id, LoanAccount.status == "active"
            )
        ).all()

        if not loans:
            await update.message.reply_text(
                "❌ You don't have any active loans.\n\n"
                "Use /addloan to add a loan first."
            )
            return ConversationHandler.END

        context.user_data["db_user_id"] = str(db_user.id)
        context.user_data["repay_data"] = {}
        context.user_data["available_loans"] = [
            {
                "id": str(loan.id),
                "name": loan.loan_name,
                "balance": loan.remaining_balance,
            }
            for loan in loans
        ]

    # Show loan selection
    keyboard = []
    for loan in loans[:10]:
        keyboard.append(
            [
                InlineKeyboardButton(
                    f"💳 {loan.loan_name} (₹{loan.remaining_balance:,.2f})",
                    callback_data=f"repayloan_{loan.id}",
                )
            ]
        )
    keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="repay_cancel")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "💸 <b>Record Loan Repayment</b>\n\n" "Which loan are you paying?",
        reply_markup=reply_markup,
        parse_mode="HTML",
    )
    return REPAY_SELECT_LOAN


async def loan_repay_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle loan selection for repayment"""
    query = update.callback_query
    await query.answer()

    if query.data == "repay_cancel":
        await query.edit_message_text("❌ Repayment cancelled.")
        return ConversationHandler.END

    loan_id = query.data.replace("repayloan_", "")
    context.user_data["repay_data"]["loan_id"] = loan_id

    # Get loan details
    available_loans = context.user_data["available_loans"]
    selected_loan = next((l for l in available_loans if l["id"] == loan_id), None)

    if not selected_loan:
        await query.edit_message_text("❌ Loan not found. Please try again.")
        return ConversationHandler.END

    await query.edit_message_text(
        f"✅ Loan: <b>{selected_loan['name']}</b>\n"
        f"📊 Remaining: ₹{selected_loan['balance']:,.2f}\n\n"
        "How much are you paying?\n"
        "Example: <code>5000</code>",
        parse_mode="HTML",
    )
    return REPAY_AMOUNT


async def loan_repay_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle repayment amount input"""
    try:
        amount = Decimal(update.message.text.strip())
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive. Try again:")
            return REPAY_AMOUNT

        # Check if amount exceeds remaining balance
        available_loans = context.user_data["available_loans"]
        loan_id = context.user_data["repay_data"]["loan_id"]
        selected_loan = next((l for l in available_loans if l["id"] == loan_id), None)

        if amount > selected_loan["balance"]:
            await update.message.reply_text(
                f"⚠️ Amount exceeds remaining balance (₹{selected_loan['balance']:,.2f}).\n\n"
                "Do you want to continue anyway? (Y/N)"
            )
            context.user_data["repay_data"]["amount_warning"] = True

        context.user_data["repay_data"]["payment_amount"] = amount

        await update.message.reply_text(
            f"✅ Amount: ₹{amount:,.2f}\n\n"
            "When was this payment made?\n"
            "Format: <code>DD/MM/YYYY</code> or <code>today</code>\n"
            "Example: <code>today</code> or <code>28/12/2025</code>",
            parse_mode="HTML",
        )
        return REPAY_DATE

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid amount. Please enter a number:")
        return REPAY_AMOUNT


async def loan_repay_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle repayment date input"""
    date_text = update.message.text.strip().lower()

    try:
        if date_text == "today":
            payment_date = date.today()
        else:
            # Try different date formats
            payment_date = None
            for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"]:
                try:
                    payment_date = datetime.strptime(date_text, fmt).date()
                    break
                except ValueError:
                    continue

            if not payment_date:
                raise ValueError("Invalid date format")

        if payment_date > date.today():
            await update.message.reply_text(
                "❌ Payment date cannot be in the future. Try again:"
            )
            return REPAY_DATE

        context.user_data["repay_data"]["payment_date"] = payment_date

        # Ask for payment mode
        keyboard = [
            [
                InlineKeyboardButton(
                    "🤖 Auto-Deduct", callback_data="paymode_auto_deduct"
                )
            ],
            [
                InlineKeyboardButton(
                    "🏦 Bank Transfer", callback_data="paymode_bank_transfer"
                )
            ],
            [InlineKeyboardButton("✋ Manual", callback_data="paymode_manual")],
            [InlineKeyboardButton("💵 Cash", callback_data="paymode_cash")],
            [InlineKeyboardButton("❌ Cancel", callback_data="repay_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ Date: {payment_date.strftime('%d %b %Y')}\n\n"
            "How was this payment made?",
            reply_markup=reply_markup,
        )
        return REPAY_MODE

    except Exception:
        await update.message.reply_text(
            "❌ Invalid date format. Please use DD/MM/YYYY or 'today':"
        )
        return REPAY_DATE


async def loan_repay_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle payment mode selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "repay_cancel":
        await query.edit_message_text("❌ Repayment cancelled.")
        return ConversationHandler.END

    payment_mode = query.data.replace("paymode_", "")
    context.user_data["repay_data"]["payment_mode"] = payment_mode

    # Show confirmation
    repay_data = context.user_data["repay_data"]
    available_loans = context.user_data["available_loans"]
    selected_loan = next(
        (l for l in available_loans if l["id"] == repay_data["loan_id"]), None
    )

    mode_display = {
        "auto_deduct": "🤖 Auto-Deduct",
        "bank_transfer": "🏦 Bank Transfer",
        "manual": "✋ Manual",
        "cash": "💵 Cash",
    }

    summary = (
        "📋 <b>Repayment Summary</b>\n\n"
        f"<b>Loan:</b> {selected_loan['name']}\n"
        f"<b>Amount:</b> ₹{repay_data['payment_amount']:,.2f}\n"
        f"<b>Date:</b> {repay_data['payment_date'].strftime('%d %b %Y')}\n"
        f"<b>Mode:</b> {mode_display.get(payment_mode, payment_mode)}\n\n"
        "Confirm this repayment?"
    )

    keyboard = [
        [
            InlineKeyboardButton("✅ Confirm & Save", callback_data="repay_confirm"),
            InlineKeyboardButton("❌ Cancel", callback_data="repay_cancel"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(summary, reply_markup=reply_markup, parse_mode="HTML")
    return REPAY_CONFIRM


async def loan_repay_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Save repayment to database"""
    query = update.callback_query
    await query.answer()

    if query.data == "repay_cancel":
        await query.edit_message_text("❌ Repayment cancelled.")
        return ConversationHandler.END

    # Save to database
    db_user_id = uuid.UUID(context.user_data["db_user_id"])
    repay_data = context.user_data["repay_data"]
    loan_id = uuid.UUID(repay_data["loan_id"])

    try:
        with Session(engine) as session:
            # Get loan
            loan = session.get(LoanAccount, loan_id)
            if not loan:
                await query.edit_message_text("❌ Loan not found.")
                return ConversationHandler.END

            # Create transaction (included in spending for accurate cash flow tracking)
            transaction = Transaction(
                user_id=db_user_id,
                amount=repay_data["payment_amount"],
                merchant=f"{loan.lender} - Loan Repayment",
                transaction_type="debit",
                transaction_date=datetime.combine(
                    repay_data["payment_date"], datetime.min.time()
                ),
                description=f"Loan repayment for {loan.loan_name}",
                source="manual",
                exclude_from_spending=True,
                transaction_subtype="loan_repayment",
                linked_loan_id=loan_id,
            )
            session.add(transaction)
            session.flush()

            # Calculate interest and principal portions
            payment_amount = repay_data["payment_amount"]
            principal_portion = Decimal("0.00")
            interest_portion = Decimal("0.00")

            if loan.interest_rate and loan.interest_rate > 0:
                # Calculate monthly interest on remaining balance
                monthly_rate = loan.interest_rate / Decimal("100") / Decimal("12")
                interest_portion = loan.remaining_balance * monthly_rate

                # Principal is the remainder after interest
                principal_portion = payment_amount - interest_portion

                # If payment is less than interest, all goes to interest
                if principal_portion < 0:
                    interest_portion = payment_amount
                    principal_portion = Decimal("0.00")
            else:
                # No interest, all payment goes to principal
                principal_portion = payment_amount

            # Create repayment record
            repayment = LoanRepayment(
                loan_account_id=loan_id,
                transaction_id=transaction.id,
                payment_amount=repay_data["payment_amount"],
                principal_component=principal_portion,
                interest_component=interest_portion,
                payment_date=repay_data["payment_date"],
                payment_mode=repay_data["payment_mode"],
            )
            session.add(repayment)

            # Update loan balance - only principal reduces the balance
            loan.total_paid += repay_data["payment_amount"]
            loan.principal_paid += principal_portion
            loan.interest_paid += interest_portion
            loan.remaining_balance -= (
                principal_portion  # Only principal reduces balance
            )
            loan.updated_at = datetime.utcnow()

            # Check if fully paid
            if loan.remaining_balance <= 0:
                loan.status = "paid_off"
                loan.closed_at = datetime.utcnow()
                loan.remaining_balance = Decimal("0.00")

            session.commit()

            new_balance = loan.remaining_balance
            paid_status = "🎉 <b>Loan Fully Paid!</b>" if new_balance <= 0 else ""

            message = "✅ <b>Repayment Recorded!</b>\n\n"
            if paid_status:
                message += f"{paid_status}\n"
            message += f"💰 Payment: ₹{repay_data['payment_amount']:,.2f}\n"
            if interest_portion > 0:
                message += f"├ 📊 Interest: ₹{interest_portion:,.2f}\n"
                message += f"└ 💵 Principal: ₹{principal_portion:,.2f}\n\n"
            message += f"📉 Remaining Principal: ₹{new_balance:,.2f}\n\n"
            message += "Use /loans to view all loans"

            await query.edit_message_text(message, parse_mode="HTML")

    except Exception as e:
        await query.edit_message_text(
            f"❌ Error recording repayment: {str(e)}\n\nPlease try again."
        )

    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel conversation"""
    await update.message.reply_text("❌ Operation cancelled.")
    return ConversationHandler.END


# Create conversation handlers
loan_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("addloan", loan_start)],
    states={
        LOAN_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, loan_name)],
        LOAN_TYPE: [CallbackQueryHandler(loan_type)],
        LOAN_LENDER: [MessageHandler(filters.TEXT & ~filters.COMMAND, loan_lender)],
        LOAN_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, loan_amount)],
        LOAN_INTEREST: [
            CallbackQueryHandler(loan_interest),
            MessageHandler(filters.TEXT & ~filters.COMMAND, loan_interest),
        ],
        LOAN_TENURE: [MessageHandler(filters.TEXT & ~filters.COMMAND, loan_tenure)],
        LOAN_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, loan_date)],
        LOAN_CONFIRM: [CallbackQueryHandler(loan_confirm)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    name="loan_creation",
    persistent=False,
)

loan_repay_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("loanpay", loan_repay_start)],
    states={
        REPAY_SELECT_LOAN: [CallbackQueryHandler(loan_repay_select)],
        REPAY_AMOUNT: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, loan_repay_amount)
        ],
        REPAY_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, loan_repay_date)],
        REPAY_MODE: [CallbackQueryHandler(loan_repay_mode)],
        REPAY_CONFIRM: [CallbackQueryHandler(loan_repay_confirm)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    name="loan_repayment",
    persistent=False,
)


# ========== VIEW LOANS ==========


async def loans_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display all loans with balances and status"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Get all loans for user
        loans = session.exec(
            select(LoanAccount)
            .where(LoanAccount.user_id == db_user.id)
            .order_by(LoanAccount.created_at.desc())
        ).all()

        if not loans:
            await update.message.reply_text(
                "📋 <b>Your Loans</b>\n\n"
                "You don't have any loans tracked yet.\n\n"
                "Use /addloan to add a new loan.",
                parse_mode="HTML",
            )
            return

        # Categorize loans
        active_loans = [l for l in loans if l.status == "active"]
        paid_loans = [l for l in loans if l.status in ["paid_off", "closed"]]

        message = "💰 <b>Your Loans</b>\n\n"

        # Active loans
        if active_loans:
            message += "📌 <b>Active Loans:</b>\n\n"
            for loan in active_loans:
                progress = (
                    (loan.principal_paid / loan.principal_amount * 100)
                    if loan.principal_amount > 0
                    else 0
                )
                progress_bar = "█" * int(progress / 10) + "░" * (
                    10 - int(progress / 10)
                )

                message += f"💳 <b>{loan.loan_name}</b>\n"
                message += f"🏦 Lender: {loan.lender}\n"
                message += f"📊 Type: {loan.loan_type.replace('_', ' ').title()}\n"
                message += f"💵 Principal: ₹{loan.principal_amount:,.2f}\n"

                if loan.tenure_months:
                    years = loan.tenure_months / 12
                    message += (
                        f"⏱ Tenure: {loan.tenure_months} months ({years:.1f} years)\n"
                    )

                message += f"💰 Total Paid: ₹{loan.total_paid:,.2f}\n"
                if loan.interest_paid > 0:
                    message += f"  ├ Principal: ₹{loan.principal_paid:,.2f}\n"
                    message += f"  └ Interest: ₹{loan.interest_paid:,.2f}\n"
                message += f"📉 Remaining: ₹{loan.remaining_balance:,.2f}\n"
                message += f"📈 Progress: [{progress_bar}] {progress:.1f}%\n"

                if loan.interest_rate:
                    message += f"📊 Interest: {loan.interest_rate}% p.a.\n"

                message += f"📅 Since: {loan.disbursement_date.strftime('%d %b %Y')}\n"
                message += "\n"

        # Paid off loans
        if paid_loans:
            message += "✅ <b>Paid Off Loans:</b>\n\n"
            for loan in paid_loans:
                message += f"✓ <b>{loan.loan_name}</b>\n"
                message += f"   Paid: ₹{loan.total_paid:,.2f}\n"
                if loan.closed_at:
                    message += f"   Closed: {loan.closed_at.strftime('%d %b %Y')}\n"
                message += "\n"

        # Summary
        total_active_principal = sum(l.principal_amount for l in active_loans)
        total_active_remaining = sum(l.remaining_balance for l in active_loans)
        total_paid = sum(l.total_paid for l in active_loans)

        if active_loans:
            message += f"📊 <b>Summary:</b>\n"
            message += f"Total Borrowed: ₹{total_active_principal:,.2f}\n"
            message += f"Total Paid: ₹{total_paid:,.2f}\n"
            message += f"Total Remaining: ₹{total_active_remaining:,.2f}\n"

        message += "\n💡 Use /loanpay to record a repayment"

        await update.message.reply_text(message, parse_mode="HTML")


# ========== DELETE LOAN ==========

# Delete loan conversation states
(DELETELOAN_SELECT, DELETELOAN_CONFIRM) = range(13, 15)


async def deleteloan_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start loan deletion conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        context.user_data["db_user_id"] = str(db_user.id)

        # Get all loans (active and paid off)
        loans = session.exec(
            select(LoanAccount)
            .where(LoanAccount.user_id == db_user.id)
            .order_by(LoanAccount.created_at.desc())
        ).all()

        if not loans:
            await update.message.reply_text(
                "📋 You don't have any loans to delete.\n\n"
                "Use /addloan to add a new loan."
            )
            return ConversationHandler.END

        # Create keyboard with loan options
        keyboard = []
        for loan in loans:
            status_emoji = "✅" if loan.status in ["paid_off", "closed"] else "📌"
            button_text = (
                f"{status_emoji} {loan.loan_name} - ₹{loan.remaining_balance:,.2f} "
                f"({loan.lender})"
            )
            keyboard.append(
                [
                    InlineKeyboardButton(
                        button_text, callback_data=f"deleteloan_{loan.id}"
                    )
                ]
            )

        keyboard.append(
            [InlineKeyboardButton("❌ Cancel", callback_data="deleteloan_cancel")]
        )
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "🗑️ <b>Delete Loan</b>\n\n"
            "⚠️ Warning: This will permanently delete the loan and all its repayment records.\n\n"
            "Select the loan to delete:",
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

        return DELETELOAN_SELECT


async def deleteloan_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle loan selection for deletion"""
    query = update.callback_query
    await query.answer()

    if query.data == "deleteloan_cancel":
        await query.edit_message_text("❌ Operation cancelled.")
        return ConversationHandler.END

    loan_id = uuid.UUID(query.data.replace("deleteloan_", ""))

    with Session(engine) as session:
        loan = session.get(LoanAccount, loan_id)

        if not loan:
            await query.edit_message_text("❌ Loan not found.")
            return ConversationHandler.END

        context.user_data["deleteloan_id"] = str(loan_id)

        # Show confirmation
        keyboard = [
            [
                InlineKeyboardButton(
                    "⚠️ Yes, Delete Permanently", callback_data="deleteloan_confirm_yes"
                )
            ],
            [
                InlineKeyboardButton(
                    "❌ No, Keep It", callback_data="deleteloan_confirm_no"
                )
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            f"⚠️ <b>Confirm Deletion</b>\n\n"
            f"💳 Loan: {loan.loan_name}\n"
            f"🏦 Lender: {loan.lender}\n"
            f"📊 Type: {loan.loan_type.replace('_', ' ').title()}\n"
            f"💵 Principal: ₹{loan.principal_amount:,.2f}\n"
            f"💰 Total Paid: ₹{loan.total_paid:,.2f}\n"
            f"📉 Remaining: ₹{loan.remaining_balance:,.2f}\n\n"
            f"Are you sure you want to delete this loan?\n"
            f"This action cannot be undone!",
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

        return DELETELOAN_CONFIRM


async def deleteloan_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Confirm and delete loan"""
    query = update.callback_query
    await query.answer()

    if query.data == "deleteloan_confirm_no":
        await query.edit_message_text("✅ Loan deletion cancelled. Your loan is safe!")
        return ConversationHandler.END

    # Check if loan_id exists in context
    if "deleteloan_id" not in context.user_data:
        await query.edit_message_text(
            "❌ Error: Loan ID not found in session.\n\n"
            "Please try again with /deleteloan"
        )
        return ConversationHandler.END

    try:
        loan_id = uuid.UUID(context.user_data["deleteloan_id"])
    except (KeyError, ValueError) as e:
        await query.edit_message_text(
            f"❌ Error: Invalid loan ID.\n\n" f"Please try again with /deleteloan"
        )
        return ConversationHandler.END

    try:
        with Session(engine) as session:
            loan = session.get(LoanAccount, loan_id)

            if not loan:
                await query.edit_message_text("❌ Loan not found.")
                return ConversationHandler.END

            loan_name = loan.loan_name
            loan_lender = loan.lender
            loan_remaining = loan.remaining_balance

            # Delete all repayments first
            repayments = session.exec(
                select(LoanRepayment).where(LoanRepayment.loan_account_id == loan_id)
            ).all()

            for repayment in repayments:
                session.delete(repayment)

            # Flush to ensure repayments are deleted before loan
            session.flush()

            # Delete the loan
            session.delete(loan)
            session.commit()

            await query.edit_message_text(
                f"✅ <b>Loan Deleted Successfully!</b>\n\n"
                f"💳 {loan_name}\n"
                f"🏦 {loan_lender}\n"
                f"📉 Remaining balance: ₹{loan_remaining:,.2f}\n\n"
                f"The loan and all its repayment records have been removed.",
                parse_mode="HTML",
            )

    except Exception as e:
        print("error", e)
        await query.edit_message_text(
            f"❌ Error deleting loan: {str(e)}\n\nPlease try again."
        )

    return ConversationHandler.END


# Delete loan conversation handler
deleteloan_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("deleteloan", deleteloan_start)],
    states={
        DELETELOAN_SELECT: [CallbackQueryHandler(deleteloan_select)],
        DELETELOAN_CONFIRM: [CallbackQueryHandler(deleteloan_confirm)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    name="loan_deletion",
    persistent=False,
)
