# Telegram Expense Management Bot

A comprehensive personal expense management system with Telegram bot interface, featuring real-time email monitoring, multi-card management, peer-to-peer debt tracking, and advanced analytics.

## 🚀 Features

### Core Financial Tracking
- **📧 Email Integration**: Real-time transaction capture from bank emails using Gmail Push Notifications (PubSub)
- **💳 Card Management**: Track multiple credit/debit cards with consolidated view
- **💰 Manual Entry**: Add transactions manually with category selection
- **🔄 Subscriptions**: Automatic subscription tracking (Netflix, YouTube Premium, etc.) with reminders

### Social Features
- **👥 Peer-to-Peer Tracking**: 
  - Borrow money from friends with automatic balance tracking
  - Lend money to friends with settlement reminders
  - Manual entry for GPay/UPI payments from friends
- **🍕 Expense Splits**: Split bills with multiple friends (equal or custom amounts)
- **📊 Consolidated Balances**: See who owes you and whom you owe in one view

### Data & Analytics
- **📈 Analytics & Reports**: Category-wise spending, monthly trends, top merchants
- **� Smart Search**: Search transactions by merchant, amount, or description
- **📑 Export Options**: Excel/CSV export, Google Sheets sync
- **💾 Database Storage**: All transactions stored in PostgreSQL with full history
- **📧 Multiple Email Accounts**: Monitor different Gmail accounts for different cards

### ✨ New Features (Recently Added)

- **💸 Loan Management**: Track personal loans (taken/given) with interactive conversation flow
- **💳 EMI Tracking**: Card EMI management with installment tracking and schedules
- **🔄 Self Transfers**: Track money movement between your own accounts (excluded from spending)
- **👛 Wallet Integration**: Digital wallet management (PayTM, PhonePe, GPay) with transaction history
- **📝 Description Search**: Search transactions by merchant name OR description field
- **🎯 Interactive UI**: All features built with button-based conversation flows from day one

### Future Enhancements
- **📊 Enhanced Categories**: Deep-dive spending breakdown with sub-categories and trends
- **📈 SIP Tracking**: Systematic Investment Plan monitoring (planned)
- **📊 Stocks & Mutual Funds**: Investment portfolio tracking (planned)

### Technical Features
- **⚡ Real-time Updates**: Webhook-based Telegram notifications with inline action buttons
- **🔐 Secure**: Email credentials encrypted with AES-256
- **🚀 Fast**: Async operations with FastAPI and PostgreSQL

## 🛠️ Tech Stack

- **Backend**: FastAPI (Python 3.11+) with async support
- **Database**: PostgreSQL with SQLModel ORM
- **Bot Framework**: python-telegram-bot v20+ (webhook mode)
- **Background Tasks**: APScheduler for email sync and reminders
- **Caching**: Redis for session management
- **Email**: Gmail API with Push Notifications (Google Cloud PubSub)

## 📋 Prerequisites

- Python 3.11 or higher
- PostgreSQL 14+
- Redis 6+
- Telegram Bot Token (from [@BotFather](https://t.me/botfather))
- Gmail API credentials (optional, for email sync)

## 🔧 Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd ExpenseManagementBot
```

### 2. Create virtual environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.sample .env
# Edit .env with your configuration
```

### 5. Setup database

```bash
# Create PostgreSQL database
createdb expense_bot

# Run migrations
alembic upgrade head
```

### 6. Run the application

```bash
# Development mode
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Production mode with multiple workers
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

## 🤖 Telegram Bot Setup

### 1. Create bot with BotFather

1. Open [@BotFather](https://t.me/botfather) on Telegram
2. Send `/newbot` and follow instructions
3. Copy the bot token to `.env` file

### 2. Set webhook

The webhook is automatically set on application startup. Make sure your `WEBHOOK_URL` in `.env` is accessible from the internet.

For local development, use ngrok:

```bash
ngrok http 8000
# Copy the https URL to WEBHOOK_URL in .env
```

### 3. Configure Gmail Push Notifications (Optional - for email monitoring)

1. Create a Google Cloud Project
2. Enable Gmail API and Cloud Pub/Sub API
3. Create OAuth 2.0 credentials
4. Set up Pub/Sub topic and subscription
5. Configure watch on Gmail mailbox
6. Add credentials to `.env` file

Detailed setup instructions: See `docs/GMAIL_SETUP.md` (TODO)

## 📱 Bot Commands

### Transaction Management
- `/start` - Initialize bot and create user profile
- `/help` - Show all available commands
- `/add <amount> <merchant>` - Add manual transaction
- `/transactions` - View recent transactions
- `/categories` - Manage spending categories

### Card Management
- `/cards` - List all cards
- `/addcard` - Add a new card
- `/addemail` - Connect email account for transaction monitoring

### Friends & Debts
- `/friends` - Show friends and balances
- `/addfriend <name>` - Add a new friend
- `/borrow <amount> <friend> <reason>` - Record money borrowed from friend
- `/lend <amount> <friend> <reason>` - Record money lent to friend
- `/settle <friend> <amount>` - Settle debt with friend
- `/balances` - View all outstanding balances

### Expense Splits
- `/split` - Create expense split (interactive)
- `/split <amount> <friend1> <friend2> ...` - Quick equal split
- `/splitpast <date> <amt> <friends> <desc>` - Create past date split
- `/friendpaid <amount> <friend> <desc>` - Friend paid for you
- `/friendpaidpast <date> <amt> <friend> <desc>` - Past friend payment
- `/splits` - View active splits
- `/settle <friend>` - Settle with friend
- `/settlewith <friend>` - Settle all splits with friend

### Subscriptions
- `/recurring` - View all subscriptions
- `/addrecurring` - Add new subscription (interactive)
- `/pauserecurring <id>` - Pause a subscription

### New Features (Loans, EMIs, Transfers, Wallets)
- `/addloan` - Record a loan taken or given (interactive)
- `/loanpay` - Record loan repayment (interactive)
- `/loans` - View all loans with balances
- `/deleteloan` - Delete a loan record (interactive)
- `/addemi` - Create EMI with installment schedule (interactive)
- `/emis` - View all EMIs with payment schedule
- `/emipay` - Record EMI payment (interactive)
- `/deleteemi` - Delete an EMI record (interactive)
- `/transfer` - Record transfer between own accounts (interactive)
- `/addwallet` - Add digital wallet (PayTM, PhonePe, etc.) (interactive)
- `/walletload` - Load money to wallet (interactive)
- `/wallets` - View all wallets with balances

### Analytics & Export
- `/stats` - View spending analytics dashboard
- `/stats category` - Category-wise breakdown
- `/stats monthly` - Monthly spending trend
- `/export` - Export transactions to Excel/Google Sheets
- `/budget <category> <limit>` - Set budget for category

### Settings
- `/settings` - Configure bot settings
- `/timezone` - Change timezone
- `/currency` - Change default currency

## 🗄️ Database Schema

The application uses PostgreSQL with the following main tables:

### Core Tables
- `users` - User profiles with Telegram integration
- `email_accounts` - Connected email accounts (encrypted credentials)
- `credit_cards` - Card information with limits and rewards
- `transactions` - All financial transactions with categorization
- `transaction_categories` - User-defined spending categories with budgets

### Subscriptions
- `recurring_payments` - Subscription tracking (Netflix, etc.)
- `recurring_payment_history` - Payment history and reconciliation

### Social Features
- `friends` - Friend contacts with UPI/payment details
- `peer_transactions` - Borrow/lend records with settlement tracking
- `expense_splits` - Split expense tracking
- `split_participants` - Individual participant shares and settlements

### New Feature Tables
- `loan_accounts` - Personal loan tracking (taken/given)
- `loan_repayments` - Loan repayment history
- `emis` - EMI records with total and monthly amounts
- `emi_installments` - Individual EMI installment schedule
- `account_transfers` - Transfers between own accounts
- `wallets` - Digital wallet information
- `wallet_transactions` - Wallet transaction history
- `recurring_occurrences` - Flexible recurring payment tracking

### Future Tables (Planned)
- `investment_sips` - SIP investment tracking
- `sip_investments` - Individual SIP transactions
- `investments` - Stocks and mutual funds portfolio

## 🔐 Security

- Email credentials encrypted using Fernet (AES-256)
- Webhook signature verification
- JWT-based API authentication
- SQL injection prevention via SQLModel
- Rate limiting on API endpoints

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_transactions.py
```

## 📊 API Documentation

Once the application is running, visit:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🔄 Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

## 📁 Project Structure

```
ExpenseManagementBot/
├── main.py                      # FastAPI application entry point
├── requirements.txt             # Python dependencies
├── .env.sample                  # Environment variables template
├── alembic.ini                  # Alembic configuration
├── README.md                    # This file
├── app/
│   ├── __init__.py
│   ├── config.py               # Application settings
│   ├── database.py             # Database connection and session
│   ├── models/                 # SQLModel database models
│   │   ├── user.py
│   │   ├── transaction.py
│   │   ├── credit_card.py (6300+ lines)
│   │   ├── handlers.py         # Handler registration (1141 lines)
│   │   ├── commands.py         # Core commands (2855 lines)
│   │   ├── conversations.py    # Split & recurring conversations (815 lines)
│   │   ├── keyboards.py        # Keyboard layouts
│   │   ├── smart_handlers.py   # Smart message handlers
│   │   ├── features/           # New features (modular)
│   │   │   ├── loans.py        # Loan management (~700 lines)
│   │   │   ├── emis.py         # EMI tracking (~600 lines)
│   │   │   └── transfers_wallets.py  # Transfers & wallets (~250 lines)
│   │   └── README.md           # Bot structure documentation         # Pydantic request/response schemas
│   │   └── transaction.py
│   ├── api/                    # FastAPI route handlers
│   │   ├── transactions.py
│   │   ├── credit_cards.py
│   │   ├── friends.py
│   │   └── analytics.py
│   ├── telegram/               # Telegram bot handlers
│   │   ├── handlers.py
│   │   ├── keyboards.py
│   │   └── commands.py
│   ├── services/               # Business logic layer
│   │   ├── email_processor.py
│   │   ├── transaction_service.py
│   │   ├── split_calculator.py
│   │   └── analytics_service.py
│   └── background/             # Background tasks
│       ├── email_sync.py
│       └── reminders.py
├── alembic/                    # Database migrations
│   └── versions/
└── tests/                      # Test suite
    ├── test_transactions.py
    ├── test_splits.py
    └── test_analytics.py
```

## 🚀 Deployment

### Using Docker

```bash
docker build -t expense-bot .
docker run -d -p 8000:8000 --env-file .env expense-bot
```

### Using Docker Compose

```bash
docker-compose up -d
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License.

## 🐛 Known Issues

- Email parsing may vary across different banks
- Some bank emails may require custom regex patterns

## 📞 Support

For issues and questions:
- Open an issue on GitHub
- Contact via Telegram: [@yourusername]

## 🗺️ Roadmap & Progress

### ✅ Phase 1: MVP - Core Features (COMPLETED)
- [x] Project structure and configuration
- [x] Database models (User, Transaction, Card, Friend, Split)
- [x] Basic Telegram bot commands
- [x] User authentication & registration
- [x] Manual transaction entry with categories
- [x] Transaction viewing and filtering
- [x] Basic analytics (total spent, category breakdown)
- [x] Interactive button-based UI for all features

### ✅ Phase 2: Social Features (COMPLETED)
- [x] Friend management (add, edit, delete)
- [x] Borrow/lend transaction recording
- [x] Expense split creation (equal and custom amounts)
- [x] Debt settlement workflows
- [x] Balance consolidation views
- [x] Friend-paid expense tracking
- [x] Settlement recording and marking

### ✅ Phase 3: Subscriptions (COMPLETED)
- [x] Subscription tracking (Netflix, YouTube, etc.)
- [x] Automated reminders before billing
- [x] Interactive conversation-based subscription creation
- [x] Pause/resume subscription functionality
- [x] Subscription management with action buttons

### ✅ Phase 4: Advanced Financial Tracking (COMPLETED)
- [x] Loan management (taken/given) with interactive flow
- [x] Loan repayment tracking with principal/interest breakdown
- [x] EMI tracking with installment schedules
- [x] Auto-payment for overdue installments
- [x] EMI payment recording with transaction linkage
- [x] Self-transfer tracking (excluded from spending)
- [x] Digital wallet integration (PayTM, PhonePe, GPay)
- [x] Wallet loading and transaction history
- [x] Delete functionality for loans and EMIs

### ✅ Phase 5: Analytics & Insights (COMPLETED)
- [x] Advanced analytics & visualizations
- [x] Budget tracking with category limits
- [x] Spending trends analysis (6 months)
- [x] Category-wise breakdown with percentages
- [x] Card utilization tracking
- [x] Excel/CSV export functionality
- [x] Search by merchant name or description

### 🔄 Phase 6: Email Integration (IN PROGRESS)
- [x] Gmail API setup with OAuth2
- [x] Gmail Push Notifications (PubSub) configuration
- [ ] Email parsing for multiple banks (HDFC, ICICI, Axis, SBI)
- [ ] Telegram notifications with inline confirmation buttons
- [ ] Transaction reconciliation and deduplication
- [ ] Multiple email account support

### 📋 Phase 7: Investment Tracking (PLANNED)
- [ ] SIP management and tracking
- [ ] Stock portfolio integration
- [ ] Investment analytics
- [ ] Mutual fund tracking
- [ ] Returns calculation

### 🎯 Completion Status

**Overall Progress:** 75% Complete

| Phase | Status | Completion |
|-------|--------|------------|
| Phase 1: Core MVP | ✅ Complete | 100% |
| Phase 2: Social Features | ✅ Complete | 100% |
| Phase 3: Subscriptions | ✅ Complete | 100% |
| Phase 4: Advanced Financial | ✅ Complete | 100% |
| Phase 5: Analytics | ✅ Complete | 100% |
| Phase 6: Email Integration | 🔄 In Progress | 30% |
| Phase 7: Investments | 📋 Planned | 0% |

---

**Created:** January 2026  
**Last Updated:** January 3, 2026  
**Current Status:** Phase 6 - Email Integration In Progress  
**Bot Lines of Code:** 6,300+ lines (commands, handlers, conversations, features)  
**Next Milestone:** Complete email integration for automatic transaction capture
