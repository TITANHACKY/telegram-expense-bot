"""
EMI management conversation handlers with interactive flow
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
from dateutil.relativedelta import relativedelta
from decimal import Decimal
import uuid

from app.database import engine
from app.models.user import User
from app.models.credit_card import CreditCard
from app.models.emi import EMI, EMIInstallment
from app.models.transaction import Transaction

# Conversation states
(
    EMI_NAME,
    EMI_MERCHANT,
    EMI_CARD,
    EMI_AMOUNT,
    EMI_DOWN,
    EMI_TENURE,
    EMI_INTEREST,
    EMI_START_DATE,
    EMI_AUTO,
    EMI_CONFIRM,
) = range(10)


async def emi_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start EMI creation conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        context.user_data["db_user_id"] = str(db_user.id)
        context.user_data["emi_data"] = {}

    await update.message.reply_text(
        "💳 <b>Add New EMI</b>\n\n"
        "Let's set up your EMI tracking.\n\n"
        "What did you purchase on EMI?\n"
        "Example: <i>iPhone 15</i>, <i>Laptop</i>, <i>Refrigerator</i>\n\n"
        "Or /cancel to stop",
        parse_mode="HTML",
    )
    return EMI_NAME


async def emi_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle EMI name input"""
    emi_name = update.message.text.strip()

    if len(emi_name) < 2:
        await update.message.reply_text(
            "❌ EMI name must be at least 2 characters. Please try again:"
        )
        return EMI_NAME

    context.user_data["emi_data"]["emi_name"] = emi_name

    await update.message.reply_text(
        f"✅ Purchase: <b>{emi_name}</b>\n\n"
        "Which merchant or store?\n"
        "Example: <i>Amazon</i>, <i>Flipkart</i>, <i>Apple Store</i>",
        parse_mode="HTML",
    )
    return EMI_MERCHANT


async def emi_merchant(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle merchant name input"""
    merchant = update.message.text.strip()
    context.user_data["emi_data"]["merchant"] = merchant

    # Get user's credit cards
    db_user_id = uuid.UUID(context.user_data["db_user_id"])

    with Session(engine) as session:
        cards = session.exec(
            select(CreditCard).where(
                CreditCard.user_id == db_user_id, CreditCard.is_active == True
            )
        ).all()

        if cards:
            context.user_data["available_cards"] = [
                {"id": str(card.id), "name": f"{card.card_name} - {card.card_type}"}
                for card in cards
            ]

            keyboard = []
            for card in cards[:10]:
                keyboard.append(
                    [
                        InlineKeyboardButton(
                            f"💳 {card.card_name} - {card.card_type}",
                            callback_data=f"emicard_{card.id}",
                        )
                    ]
                )
            keyboard.append(
                [InlineKeyboardButton("⏭️ Skip (No Card)", callback_data="emicard_none")]
            )
            keyboard.append(
                [InlineKeyboardButton("❌ Cancel", callback_data="emi_cancel")]
            )

            reply_markup = InlineKeyboardMarkup(keyboard)

            await update.message.reply_text(
                f"✅ Merchant: <b>{merchant}</b>\n\n"
                "Which credit card is this EMI on?",
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
        else:
            # No cards, skip card selection
            context.user_data["emi_data"]["credit_card_id"] = None

            await update.message.reply_text(
                f"✅ Merchant: <b>{merchant}</b>\n\n"
                "What's the total purchase amount?\n"
                "Example: <code>50000</code>",
                parse_mode="HTML",
            )
            return EMI_AMOUNT

    return EMI_CARD


async def emi_card(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle credit card selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "emi_cancel":
        await query.edit_message_text("❌ EMI creation cancelled.")
        return ConversationHandler.END

    if query.data == "emicard_none":
        context.user_data["emi_data"]["credit_card_id"] = None
    else:
        card_id = query.data.replace("emicard_", "")
        context.user_data["emi_data"]["credit_card_id"] = card_id

    await query.edit_message_text(
        "What's the total purchase amount?\n" "Example: <code>50000</code>",
        parse_mode="HTML",
    )
    return EMI_AMOUNT


async def emi_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle total amount input"""
    try:
        amount = Decimal(update.message.text.strip())
        if amount <= 0:
            await update.message.reply_text("❌ Amount must be positive. Try again:")
            return EMI_AMOUNT

        context.user_data["emi_data"]["total_amount"] = amount

        # Ask for down payment
        keyboard = [
            [
                InlineKeyboardButton(
                    "📝 Enter Down Payment", callback_data="emi_with_down"
                )
            ],
            [InlineKeyboardButton("⏭️ No Down Payment", callback_data="emi_no_down")],
            [InlineKeyboardButton("❌ Cancel", callback_data="emi_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ Total: ₹{amount:,.2f}\n\n" "Was there a down payment?",
            reply_markup=reply_markup,
        )
        return EMI_DOWN

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid amount. Please enter a number:")
        return EMI_AMOUNT


async def emi_down(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle down payment input or skip"""
    query = update.callback_query

    if query:
        await query.answer()

        if query.data == "emi_cancel":
            await query.edit_message_text("❌ EMI creation cancelled.")
            return ConversationHandler.END

        if query.data == "emi_no_down":
            context.user_data["emi_data"]["down_payment"] = Decimal("0.00")

            await query.edit_message_text(
                "⏭️ No down payment\n\n"
                "How many months (tenure)?\n"
                "Example: <code>6</code> for 6 months, <code>12</code> for 12 months",
                parse_mode="HTML",
            )
            return EMI_TENURE

        if query.data == "emi_with_down":
            await query.edit_message_text(
                "How much was the down payment?\n" "Example: <code>10000</code>",
                parse_mode="HTML",
            )
            return EMI_DOWN

    # Handle text input for down payment
    try:
        down_payment = Decimal(update.message.text.strip())
        total = context.user_data["emi_data"]["total_amount"]

        if down_payment < 0 or down_payment >= total:
            await update.message.reply_text(
                f"❌ Down payment must be between 0 and {total}. Try again:"
            )
            return EMI_DOWN

        context.user_data["emi_data"]["down_payment"] = down_payment

        await update.message.reply_text(
            f"✅ Down Payment: ₹{down_payment:,.2f}\n\n"
            "How many months (tenure)?\n"
            "Example: <code>6</code> for 6 months, <code>12</code> for 12 months",
            parse_mode="HTML",
        )
        return EMI_TENURE

    except (ValueError, Exception):
        await update.message.reply_text(
            "❌ Invalid down payment. Please enter a number:"
        )
        return EMI_DOWN


async def emi_tenure(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle tenure input"""
    try:
        tenure = int(update.message.text.strip())
        if tenure <= 0 or tenure > 120:
            await update.message.reply_text(
                "❌ Tenure must be between 1 and 120 months. Try again:"
            )
            return EMI_TENURE

        context.user_data["emi_data"]["total_tenure"] = tenure

        # Calculate EMI amount (simple division, no interest)
        total = context.user_data["emi_data"]["total_amount"]
        down = context.user_data["emi_data"]["down_payment"]
        emi_amount = (total - down) / tenure

        context.user_data["emi_data"]["emi_amount"] = emi_amount

        # Ask for interest rate (optional)
        keyboard = [
            [
                InlineKeyboardButton(
                    "📝 Enter Interest", callback_data="emi_with_interest"
                )
            ],
            [InlineKeyboardButton("⏭️ No Interest", callback_data="emi_no_interest")],
            [InlineKeyboardButton("❌ Cancel", callback_data="emi_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ Tenure: {tenure} months\n"
            f"💰 Monthly EMI: ~₹{emi_amount:,.2f}\n\n"
            "Is there any interest on this EMI?",
            reply_markup=reply_markup,
        )
        return EMI_INTEREST

    except (ValueError, Exception):
        await update.message.reply_text("❌ Invalid tenure. Please enter a number:")
        return EMI_TENURE


async def emi_interest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle interest rate input or skip"""
    query = update.callback_query

    if query:
        await query.answer()

        if query.data == "emi_cancel":
            await query.edit_message_text("❌ EMI creation cancelled.")
            return ConversationHandler.END

        if query.data == "emi_no_interest":
            context.user_data["emi_data"]["interest_rate"] = None

            await query.edit_message_text(
                "⏭️ No interest\n\n"
                "When does the first EMI start?\n"
                "Format: <code>DD/MM/YYYY</code> or <code>next month</code>",
                parse_mode="HTML",
            )
            return EMI_START_DATE

        if query.data == "emi_with_interest":
            await query.edit_message_text(
                "What's the annual interest rate (%)?\n"
                "Example: <code>15</code> for 15% per annum",
                parse_mode="HTML",
            )
            return EMI_INTEREST

        # If we get here, something went wrong with callback
        return EMI_INTEREST

    # Handle text input for interest (only when not a callback query)
    try:
        interest_rate = Decimal(update.message.text.strip())
        if interest_rate < 0 or interest_rate > 100:
            await update.message.reply_text(
                "❌ Interest rate must be between 0 and 100. Try again:"
            )
            return EMI_INTEREST

        context.user_data["emi_data"]["interest_rate"] = interest_rate

        # Recalculate EMI with reducing balance method
        total = context.user_data["emi_data"]["total_amount"]
        down = context.user_data["emi_data"]["down_payment"]
        tenure = context.user_data["emi_data"]["total_tenure"]
        principal = total - down

        # Calculate EMI using reducing balance formula: EMI = [P × r × (1+r)^n] / [(1+r)^n - 1]
        monthly_rate = interest_rate / Decimal("100") / Decimal("12")

        # Calculate (1 + r)^n
        one_plus_r_power_n = (Decimal("1") + monthly_rate) ** tenure

        # EMI formula
        emi_amount = (principal * monthly_rate * one_plus_r_power_n) / (
            one_plus_r_power_n - Decimal("1")
        )

        context.user_data["emi_data"]["emi_amount"] = emi_amount

        # Calculate approximate total interest
        total_payable = emi_amount * tenure
        total_interest = total_payable - principal

        await update.message.reply_text(
            f"✅ Interest: {interest_rate}% p.a.\n"
            f"💰 Monthly EMI: ₹{emi_amount:,.2f}\n"
            f"📊 Total Interest: ~₹{total_interest:,.2f}\n"
            f"💵 Total Payable: ₹{total_payable:,.2f}\n\n"
            "When does the first EMI start?\n"
            "Format: <code>DD/MM/YYYY</code> or <code>next month</code>",
            parse_mode="HTML",
        )
        return EMI_START_DATE

    except (ValueError, Exception):
        await update.message.reply_text(
            "❌ Invalid interest rate. Please enter a number:"
        )
        return EMI_INTEREST


async def emi_start_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle first installment date"""
    date_text = update.message.text.strip().lower()

    try:
        if date_text == "next month":
            first_date = date.today() + relativedelta(months=1)
            first_date = first_date.replace(day=5)  # Set to 5th of next month
        else:
            # Try different date formats
            first_date = None
            for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"]:
                try:
                    first_date = datetime.strptime(date_text, fmt).date()
                    break
                except ValueError:
                    continue

            if not first_date:
                raise ValueError("Invalid date format")

        context.user_data["emi_data"]["first_installment_date"] = first_date
        context.user_data["emi_data"]["purchase_date"] = date.today()

        # Ask about auto-deduction
        keyboard = [
            [InlineKeyboardButton("✅ Yes, Auto-Deduct", callback_data="emi_auto_yes")],
            [InlineKeyboardButton("❌ No, Manual", callback_data="emi_auto_no")],
            [InlineKeyboardButton("🚫 Cancel", callback_data="emi_cancel")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"✅ First EMI: {first_date.strftime('%d %b %Y')}\n\n"
            "Will this EMI be auto-deducted monthly?",
            reply_markup=reply_markup,
        )
        return EMI_AUTO

    except Exception:
        await update.message.reply_text(
            "❌ Invalid date format. Please use DD/MM/YYYY or 'next month':"
        )
        return EMI_START_DATE


async def emi_auto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle auto-deduct selection"""
    query = update.callback_query
    await query.answer()

    if query.data == "emi_cancel":
        await query.edit_message_text("❌ EMI creation cancelled.")
        return ConversationHandler.END

    auto_deduct = query.data == "emi_auto_yes"
    context.user_data["emi_data"]["auto_deduct"] = auto_deduct

    # Show confirmation summary
    emi_data = context.user_data["emi_data"]
    down = emi_data["down_payment"]
    total = emi_data["total_amount"]
    financed = total - down

    interest_display = (
        f"{emi_data['interest_rate']}% p.a."
        if emi_data.get("interest_rate")
        else "No interest"
    )

    summary = (
        "📋 <b>EMI Summary</b>\n\n"
        f"<b>Purchase:</b> {emi_data['emi_name']}\n"
        f"<b>Merchant:</b> {emi_data['merchant']}\n"
        f"<b>Total:</b> ₹{total:,.2f}\n"
        f"<b>Down Payment:</b> ₹{down:,.2f}\n"
        f"<b>Financed:</b> ₹{financed:,.2f}\n"
        f"<b>Tenure:</b> {emi_data['total_tenure']} months\n"
        f"<b>Monthly EMI:</b> ₹{emi_data['emi_amount']:,.2f}\n"
        f"<b>Interest:</b> {interest_display}\n"
        f"<b>First EMI:</b> {emi_data['first_installment_date'].strftime('%d %b %Y')}\n"
        f"<b>Auto-Deduct:</b> {'Yes' if auto_deduct else 'No'}\n\n"
        "Confirm and create EMI?"
    )

    keyboard = [
        [
            InlineKeyboardButton("✅ Confirm & Save", callback_data="emi_confirm"),
            InlineKeyboardButton("❌ Cancel", callback_data="emi_cancel"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(summary, reply_markup=reply_markup, parse_mode="HTML")
    return EMI_CONFIRM


async def emi_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Save EMI to database"""
    query = update.callback_query
    await query.answer()

    if query.data == "emi_cancel":
        await query.edit_message_text("❌ EMI creation cancelled.")
        return ConversationHandler.END

    # Save to database
    db_user_id = uuid.UUID(context.user_data["db_user_id"])
    emi_data = context.user_data["emi_data"]

    try:
        with Session(engine) as session:
            # Create EMI record
            card_id = (
                uuid.UUID(emi_data["credit_card_id"])
                if emi_data.get("credit_card_id")
                else None
            )

            new_emi = EMI(
                user_id=db_user_id,
                credit_card_id=card_id,
                emi_name=emi_data["emi_name"],
                merchant=emi_data["merchant"],
                total_amount=emi_data["total_amount"],
                down_payment=emi_data["down_payment"],
                emi_amount=emi_data["emi_amount"],
                interest_rate=emi_data.get("interest_rate"),
                total_tenure=emi_data["total_tenure"],
                purchase_date=emi_data["purchase_date"],
                first_installment_date=emi_data["first_installment_date"],
                auto_deduct=emi_data["auto_deduct"],
                remaining_balance=emi_data["total_amount"] - emi_data["down_payment"],
                status="active",
            )
            session.add(new_emi)
            session.flush()

            # Create installment records and auto-pay past dues
            installment_date = emi_data["first_installment_date"]
            today = date.today()
            auto_paid_count = 0

            for i in range(1, emi_data["total_tenure"] + 1):
                # Check if this installment is overdue (past date)
                is_overdue = installment_date < today

                installment = EMIInstallment(
                    emi_id=new_emi.id,
                    installment_number=i,
                    installment_amount=emi_data["emi_amount"],
                    due_date=installment_date,
                    status="paid" if is_overdue else "pending",
                    paid_date=installment_date if is_overdue else None,
                )
                session.add(installment)
                session.flush()

                # Update EMI totals for auto-paid installments
                if is_overdue:
                    # Create transaction for auto-paid installment (included in spending for accurate cash flow tracking)
                    transaction = Transaction(
                        user_id=db_user_id,
                        amount=emi_data["emi_amount"],
                        merchant=f"{emi_data['merchant']} - EMI Payment",
                        transaction_type="debit",
                        transaction_date=datetime.combine(
                            installment_date, datetime.min.time()
                        ),
                        description=f"EMI payment for {emi_data['emi_name']} (Installment {i}/{emi_data['total_tenure']})",
                        source="manual",
                        exclude_from_spending=True,
                        transaction_subtype="emi_payment",
                        linked_credit_card_id=card_id,
                    )
                    session.add(transaction)
                    session.flush()

                    installment.transaction_id = transaction.id

                    auto_paid_count += 1
                    new_emi.installments_paid += 1
                    new_emi.total_paid += emi_data["emi_amount"]
                    new_emi.remaining_balance -= emi_data["emi_amount"]

                # Next month's date
                installment_date = installment_date + relativedelta(months=1)

            session.commit()

            success_message = (
                "✅ <b>EMI Created Successfully!</b>\n\n"
                f"📋 {emi_data['emi_name']}\n"
                f"💰 Monthly: ₹{emi_data['emi_amount']:,.2f}\n"
                f"📅 {emi_data['total_tenure']} months\n"
                f"🗓 First EMI: {emi_data['first_installment_date'].strftime('%d %b %Y')}\n"
            )

            if auto_paid_count > 0:
                success_message += (
                    f"\n✅ <b>Auto-paid {auto_paid_count} past installments</b>\n"
                    f"💰 Amount: ₹{auto_paid_count * emi_data['emi_amount']:,.2f}\n"
                )

            success_message += (
                "\nUse /emis to view all EMIs\n" "Use /emipay to record a payment"
            )

            await query.edit_message_text(
                success_message,
                parse_mode="HTML",
            )

    except Exception as e:
        await query.edit_message_text(
            f"❌ Error creating EMI: {str(e)}\n\nPlease try again with /addemi"
        )

    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel conversation"""
    await update.message.reply_text("❌ Operation cancelled.")
    return ConversationHandler.END


# Create conversation handler
emi_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("addemi", emi_start)],
    states={
        EMI_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, emi_name)],
        EMI_MERCHANT: [MessageHandler(filters.TEXT & ~filters.COMMAND, emi_merchant)],
        EMI_CARD: [CallbackQueryHandler(emi_card)],
        EMI_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, emi_amount)],
        EMI_DOWN: [
            CallbackQueryHandler(emi_down),
            MessageHandler(filters.TEXT & ~filters.COMMAND, emi_down),
        ],
        EMI_TENURE: [MessageHandler(filters.TEXT & ~filters.COMMAND, emi_tenure)],
        EMI_INTEREST: [
            CallbackQueryHandler(emi_interest),
            MessageHandler(filters.TEXT & ~filters.COMMAND, emi_interest),
        ],
        EMI_START_DATE: [
            MessageHandler(filters.TEXT & ~filters.COMMAND, emi_start_date)
        ],
        EMI_AUTO: [CallbackQueryHandler(emi_auto)],
        EMI_CONFIRM: [CallbackQueryHandler(emi_confirm)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    name="emi_creation",
    persistent=False,
)


# ========== VIEW EMIs ==========


async def emis_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display all EMIs with payment schedule"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return

        # Get all EMIs for user
        emis = session.exec(
            select(EMI).where(EMI.user_id == db_user.id).order_by(EMI.created_at.desc())
        ).all()

        if not emis:
            await update.message.reply_text(
                "📋 <b>Your EMIs</b>\n\n"
                "You don't have any EMIs tracked yet.\n\n"
                "Use /addemi to add a new EMI.",
                parse_mode="HTML",
            )
            return

        # Categorize EMIs
        active_emis = [e for e in emis if e.status == "active"]
        paid_emis = [e for e in emis if e.status in ["paid_off", "cancelled"]]

        message = "💳 <b>Your EMIs</b>\n\n"

        # Active EMIs
        if active_emis:
            message += "📌 <b>Active EMIs:</b>\n\n"
            for emi in active_emis:
                progress = (
                    (emi.installments_paid / emi.total_tenure * 100)
                    if emi.total_tenure > 0
                    else 0
                )
                progress_bar = "█" * int(progress / 10) + "░" * (
                    10 - int(progress / 10)
                )

                # Get credit card info if available
                card_info = None
                if emi.credit_card_id:
                    from app.models.credit_card import CreditCard

                    card = session.exec(
                        select(CreditCard).where(CreditCard.id == emi.credit_card_id)
                    ).first()
                    if card:
                        card_info = f"{card.card_name}"

                # Get next installment
                installments = session.exec(
                    select(EMIInstallment)
                    .where(
                        EMIInstallment.emi_id == emi.id,
                        EMIInstallment.status == "pending",
                    )
                    .order_by(EMIInstallment.due_date)
                ).all()

                next_due = installments[0].due_date if installments else None

                message += f"🛍 <b>{emi.emi_name}</b>\n"
                message += f"🏪 Merchant: {emi.merchant}\n"

                if card_info:
                    message += f"💳 Card: {card_info}\n"

                message += f"💰 Monthly EMI: ₹{emi.emi_amount:,.2f}\n"
                message += f"📅 Tenure: {emi.total_tenure} months\n"
                message += (
                    f"📊 Installments: {emi.installments_paid}/{emi.total_tenure}\n"
                )
                message += f"📈 Progress: [{progress_bar}] {progress:.1f}%\n"
                message += f"💵 Total Amount: ₹{emi.total_amount:,.2f}\n"

                if emi.down_payment and emi.down_payment > 0:
                    message += f"💸 Down Payment: ₹{emi.down_payment:,.2f}\n"

                message += f"💰 Total Paid: ₹{emi.total_paid:,.2f}\n"
                message += f"📉 Remaining: ₹{emi.remaining_balance:,.2f}\n"

                if emi.interest_rate:
                    message += f"📊 Interest: {emi.interest_rate}% p.a.\n"

                if next_due:
                    days_until = (next_due - date.today()).days
                    if days_until < 0:
                        message += f"⚠️ <b>OVERDUE by {abs(days_until)} days!</b>\n"
                    elif days_until == 0:
                        message += f"⏰ <b>DUE TODAY</b>\n"
                    elif days_until <= 5:
                        message += f"🔔 Next due: {next_due.strftime('%d %b')} ({days_until} days)\n"
                    else:
                        message += f"📅 Next due: {next_due.strftime('%d %b %Y')}\n"

                if emi.auto_deduct:
                    message += "✅ Auto-deduct: ON\n"

                message += f"📅 Since: {emi.purchase_date.strftime('%d %b %Y')}\n"

                message += "\n"

        # Paid off EMIs
        if paid_emis:
            message += "✅ <b>Completed EMIs:</b>\n\n"
            for emi in paid_emis:
                status_emoji = "✓" if emi.status == "paid_off" else "❌"
                message += f"{status_emoji} <b>{emi.emi_name}</b>\n"
                message += f"   Paid: ₹{emi.total_paid:,.2f}\n"
                message += "\n"

        # Summary
        total_active_amount = sum(e.total_amount for e in active_emis)
        total_active_paid = sum(e.total_paid for e in active_emis)
        total_active_remaining = sum(e.remaining_balance for e in active_emis)
        monthly_commitment = sum(e.emi_amount for e in active_emis)

        if active_emis:
            message += f"📊 <b>Summary:</b>\n"
            message += f"Total EMI Value: ₹{total_active_amount:,.2f}\n"
            message += f"Total Paid: ₹{total_active_paid:,.2f}\n"
            message += f"Total Remaining: ₹{total_active_remaining:,.2f}\n"
            message += f"Monthly Commitment: ₹{monthly_commitment:,.2f}\n"

        message += "\n💡 Use /emipay to record a payment"

        await update.message.reply_text(message, parse_mode="HTML")


# ========== RECORD EMI PAYMENT ==========

# EMI Payment conversation states
(EMIPAY_SELECT, EMIPAY_CONFIRM) = range(2)


async def emipay_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start EMI payment recording conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        # Get active EMIs
        emis = session.exec(
            select(EMI)
            .where(EMI.user_id == db_user.id, EMI.status == "active")
            .order_by(EMI.emi_name)
        ).all()

        if not emis:
            await update.message.reply_text(
                "📋 You don't have any active EMIs.\n\nUse /addemi to add one."
            )
            return ConversationHandler.END

        context.user_data["db_user_id"] = str(db_user.id)

        # Create keyboard with EMI options
        keyboard = []
        for emi in emis:
            # Get next pending installment
            installment = session.exec(
                select(EMIInstallment)
                .where(
                    EMIInstallment.emi_id == emi.id, EMIInstallment.status == "pending"
                )
                .order_by(EMIInstallment.due_date)
            ).first()

            if installment:
                button_text = f"{emi.emi_name} - ₹{emi.emi_amount:,.2f} (Due: {installment.due_date.strftime('%d %b')})"
                keyboard.append(
                    [
                        InlineKeyboardButton(
                            button_text, callback_data=f"emipay_{emi.id}"
                        )
                    ]
                )

        keyboard.append(
            [InlineKeyboardButton("❌ Cancel", callback_data="emipay_cancel")]
        )
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "💳 <b>Record EMI Payment</b>\n\n" "Select the EMI to record payment for:",
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

        return EMIPAY_SELECT


async def emipay_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle EMI selection for payment"""
    query = update.callback_query
    await query.answer()

    if query.data == "emipay_cancel":
        await query.edit_message_text("❌ Operation cancelled.")
        return ConversationHandler.END

    emi_id = uuid.UUID(query.data.replace("emipay_", ""))
    db_user_id = uuid.UUID(context.user_data["db_user_id"])

    with Session(engine) as session:
        emi = session.get(EMI, emi_id)

        if not emi:
            await query.edit_message_text("❌ EMI not found.")
            return ConversationHandler.END

        # Get next pending installment
        installment = session.exec(
            select(EMIInstallment)
            .where(EMIInstallment.emi_id == emi.id, EMIInstallment.status == "pending")
            .order_by(EMIInstallment.due_date)
        ).first()

        if not installment:
            await query.edit_message_text(
                "✅ All installments for this EMI have been paid!"
            )
            return ConversationHandler.END

        context.user_data["emipay_emi_id"] = str(emi_id)
        context.user_data["emipay_installment_id"] = str(installment.id)

        # Show confirmation
        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Confirm Payment", callback_data="emipay_confirm_yes"
                )
            ],
            [InlineKeyboardButton("❌ Cancel", callback_data="emipay_confirm_no")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            f"💳 <b>Confirm EMI Payment</b>\n\n"
            f"📋 EMI: {emi.emi_name}\n"
            f"🏪 Merchant: {emi.merchant}\n"
            f"💰 Amount: ₹{emi.emi_amount:,.2f}\n"
            f"📅 Due Date: {installment.due_date.strftime('%d %b %Y')}\n"
            f"📊 Installment: {installment.installment_number}/{emi.total_tenure}\n\n"
            f"Record this payment?",
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

        return EMIPAY_CONFIRM


async def emipay_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Confirm and record EMI payment"""
    query = update.callback_query
    await query.answer()

    if query.data == "emipay_confirm_no":
        await query.edit_message_text("❌ Payment cancelled.")
        return ConversationHandler.END

    emi_id = uuid.UUID(context.user_data["emipay_emi_id"])
    installment_id = uuid.UUID(context.user_data["emipay_installment_id"])
    db_user_id = uuid.UUID(context.user_data.get("db_user_id", ""))

    try:
        with Session(engine) as session:
            emi = session.get(EMI, emi_id)
            installment = session.get(EMIInstallment, installment_id)

            if not emi or not installment:
                await query.edit_message_text("❌ EMI or installment not found.")
                return ConversationHandler.END

            # Create transaction (included in spending for accurate cash flow tracking)
            transaction = Transaction(
                user_id=db_user_id,
                amount=emi.emi_amount,
                merchant=f"{emi.merchant} - EMI Payment",
                transaction_type="debit",
                transaction_date=datetime.combine(date.today(), datetime.min.time()),
                description=f"EMI payment for {emi.emi_name} (Installment {installment.installment_number}/{emi.total_tenure})",
                source="manual",
                exclude_from_spending=True,
                transaction_subtype="emi_payment",
                linked_credit_card_id=emi.credit_card_id,
            )
            session.add(transaction)
            session.flush()

            # Mark installment as paid
            installment.status = "paid"
            installment.paid_date = date.today()
            installment.transaction_id = transaction.id

            # Update EMI
            emi.installments_paid += 1
            emi.total_paid += emi.emi_amount
            emi.remaining_balance -= emi.emi_amount

            # Check if fully paid
            if emi.installments_paid >= emi.total_tenure:
                emi.status = "paid_off"
                emi.remaining_balance = Decimal("0.00")

            emi.updated_at = datetime.utcnow()

            session.add(installment)
            session.add(emi)
            session.commit()

            # Success message
            remaining_installments = emi.total_tenure - emi.installments_paid
            message = (
                "✅ <b>EMI Payment Recorded!</b>\n\n"
                f"📋 {emi.emi_name}\n"
                f"💰 Paid: ₹{emi.emi_amount:,.2f}\n"
                f"📊 Installments: {emi.installments_paid}/{emi.total_tenure}\n"
            )

            if emi.status == "paid_off":
                message += f"\n🎉 <b>Congratulations! EMI fully paid!</b>\n"
            else:
                message += (
                    f"📉 Remaining: ₹{emi.remaining_balance:,.2f}\n"
                    f"📅 {remaining_installments} installments left\n"
                )

            await query.edit_message_text(message, parse_mode="HTML")

    except Exception as e:
        await query.edit_message_text(
            f"❌ Error recording payment: {str(e)}\n\nPlease try again."
        )

    return ConversationHandler.END


# EMI payment conversation handler
emipay_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("emipay", emipay_start)],
    states={
        EMIPAY_SELECT: [CallbackQueryHandler(emipay_select)],
        EMIPAY_CONFIRM: [CallbackQueryHandler(emipay_confirm)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    name="emi_payment",
    persistent=False,
)


# ========== DELETE EMI ==========

# Delete EMI conversation states
(DELETEEMI_SELECT, DELETEEMI_CONFIRM) = range(2)


async def deleteemi_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start EMI deletion conversation"""
    user = update.effective_user

    with Session(engine) as session:
        db_user = session.exec(select(User).where(User.telegram_id == user.id)).first()

        if not db_user:
            await update.message.reply_text(
                "❌ User not found. Please use /start first."
            )
            return ConversationHandler.END

        context.user_data["db_user_id"] = str(db_user.id)

        # Get all EMIs (active and paid off)
        emis = session.exec(
            select(EMI).where(EMI.user_id == db_user.id).order_by(EMI.created_at.desc())
        ).all()

        if not emis:
            await update.message.reply_text(
                "📋 You don't have any EMIs to delete.\n\n"
                "Use /addemi to add a new EMI."
            )
            return ConversationHandler.END

        # Create keyboard with EMI options
        keyboard = []
        for emi in emis:
            status_emoji = "✅" if emi.status == "paid_off" else "📌"
            button_text = (
                f"{status_emoji} {emi.emi_name} - ₹{emi.emi_amount:,.2f} "
                f"({emi.installments_paid}/{emi.total_tenure})"
            )
            keyboard.append(
                [InlineKeyboardButton(button_text, callback_data=f"deleteemi_{emi.id}")]
            )

        keyboard.append(
            [InlineKeyboardButton("❌ Cancel", callback_data="deleteemi_cancel")]
        )
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "🗑️ <b>Delete EMI</b>\n\n"
            "⚠️ Warning: This will permanently delete the EMI and all its installment records.\n\n"
            "Select the EMI to delete:",
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

        return DELETEEMI_SELECT


async def deleteemi_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle EMI selection for deletion"""
    query = update.callback_query
    await query.answer()

    if query.data == "deleteemi_cancel":
        await query.edit_message_text("❌ Operation cancelled.")
        return ConversationHandler.END

    emi_id = uuid.UUID(query.data.replace("deleteemi_", ""))

    with Session(engine) as session:
        emi = session.get(EMI, emi_id)

        if not emi:
            await query.edit_message_text("❌ EMI not found.")
            return ConversationHandler.END

        context.user_data["deleteemi_id"] = str(emi_id)

        # Show confirmation
        keyboard = [
            [
                InlineKeyboardButton(
                    "⚠️ Yes, Delete Permanently", callback_data="deleteemi_confirm_yes"
                )
            ],
            [
                InlineKeyboardButton(
                    "❌ No, Keep It", callback_data="deleteemi_confirm_no"
                )
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            f"⚠️ <b>Confirm Deletion</b>\n\n"
            f"📋 EMI: {emi.emi_name}\n"
            f"🏪 Merchant: {emi.merchant}\n"
            f"💰 Monthly: ₹{emi.emi_amount:,.2f}\n"
            f"📊 Status: {emi.installments_paid}/{emi.total_tenure} paid\n"
            f"💵 Total Paid: ₹{emi.total_paid:,.2f}\n"
            f"📉 Remaining: ₹{emi.remaining_balance:,.2f}\n\n"
            f"Are you sure you want to delete this EMI?\n"
            f"This action cannot be undone!",
            reply_markup=reply_markup,
            parse_mode="HTML",
        )

        return DELETEEMI_CONFIRM


async def deleteemi_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Confirm and delete EMI"""
    query = update.callback_query
    await query.answer()

    if query.data == "deleteemi_confirm_no":
        await query.edit_message_text("✅ EMI deletion cancelled. Your EMI is safe!")
        return ConversationHandler.END

    emi_id = uuid.UUID(context.user_data["deleteemi_id"])

    try:
        with Session(engine) as session:
            emi = session.get(EMI, emi_id)

            if not emi:
                await query.edit_message_text("❌ EMI not found.")
                return ConversationHandler.END

            emi_name = emi.emi_name
            emi_amount = emi.emi_amount

            # Delete all installments first
            installments = session.exec(
                select(EMIInstallment).where(EMIInstallment.emi_id == emi_id)
            ).all()

            for installment in installments:
                session.delete(installment)

            # Flush to ensure installments are deleted before EMI
            session.flush()

            # Delete the EMI
            session.delete(emi)
            session.commit()

            await query.edit_message_text(
                f"✅ <b>EMI Deleted Successfully!</b>\n\n"
                f"📋 {emi_name}\n"
                f"💰 ₹{emi_amount:,.2f}/month\n\n"
                f"The EMI and all its installment records have been removed.",
                parse_mode="HTML",
            )

    except Exception as e:
        await query.edit_message_text(
            f"❌ Error deleting EMI: {str(e)}\n\nPlease try again."
        )

    return ConversationHandler.END


# Delete EMI conversation handler
deleteemi_conv_handler = ConversationHandler(
    entry_points=[CommandHandler("deleteemi", deleteemi_start)],
    states={
        DELETEEMI_SELECT: [CallbackQueryHandler(deleteemi_select)],
        DELETEEMI_CONFIRM: [CallbackQueryHandler(deleteemi_confirm)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    name="emi_deletion",
    persistent=False,
)
