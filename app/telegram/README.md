# Telegram Bot Structure

## 📁 File Organization

```
app/telegram/
├── __init__.py              # Package initialization
├── handlers.py              # Main handler registration
├── commands.py              # Core bot commands (2855 lines)
├── conversations.py         # Split & recurring conversations
├── smart_handlers.py        # Smart message handlers
├── keyboards.py             # Keyboard layouts
└── features/                # New features (modular)
    ├── __init__.py          # Feature exports
    ├── loans.py             # Loan management (interactive)
    ├── emis.py              # EMI tracking (interactive)
    └── transfers_wallets.py # Transfers & wallet commands
```

## 📝 File Descriptions

### Core Files

**handlers.py** (1,141 lines)
- Registers all bot handlers (commands, conversations, callbacks)
- Main entry point for handler registration
- Imports from commands.py, conversations.py, and features/

**commands.py** (2,855 lines)
- Core bot commands: /start, /help, /add, /transactions, etc.
- Transaction management, stats, categories
- Friends, splits, settlements
- Search, trends, budgets

**conversations.py** (815 lines)
- Interactive split creation conversation
- Recurring payment conversation
- Multi-step user flows

**smart_handlers.py**
- Handle amount messages (e.g., "500 for food")
- Quick actions
- Follow-up messages
- Settlement directions

**keyboards.py**
- Inline keyboard layouts
- Button configurations

### Features Module (New)

**features/loans.py** (~700 lines)
- `/addloan` - Interactive 10-step loan creation
- `/loanpay` - Interactive 6-step loan repayment
- `/loans` - View all loans
- `/deleteloan` - Delete loan record
- Conversation handlers with state management
- Auto-updates loan balances
- Transactions excluded from spending analytics

**features/emis.py** (~600 lines)
- `/addemi` - Interactive 10-step EMI creation
- `/emipay` - Record EMI payment
- `/emis` - View all EMIs
- `/deleteemi` - Delete EMI record
- Links to credit cards
- Down payment support
- Auto-creates installment records
- Interest calculation

**features/transfers_wallets.py** (~250 lines)
- `/transfer` - Quick account transfer command
- `/addwallet` - Add digital wallet
- `/walletload` - Load money to wallet
- All excluded from spending analytics

## 🎯 Design Principles

### Modularity
- Core commands in `commands.py`
- Complex flows in `conversations.py`
- New features in `features/` directory
- Each feature is self-contained

### Separation of Concerns
- **Handlers**: Registration and routing
- **Commands**: Business logic
- **Conversations**: Multi-step interactions
- **Features**: New functionality modules

### Scalability
- Add new features without touching core files
- Feature files are independent
- Easy to test individual features
- Clear imports and exports

## 🔧 Adding New Features

To add a new feature:

1. **Create feature file** in `features/`:
   ```python
   # features/my_feature.py
   from telegram import Update
   from telegram.ext import ContextTypes, ConversationHandler
   
   async def my_feature_start(update, context):
       # ... implementation
   
   my_feature_handler = ConversationHandler(...)
   ```

2. **Export in features/__init__.py**:
   ```python
   from app.telegram.features.my_feature import my_feature_handler
   
   __all__ = [..., "my_feature_handler"]
   ```

3. **Register in handlers.py**:
   ```python
   from app.telegram.features import my_feature_handler
   
   def register_handlers(app):
       app.add_handler(my_feature_handler)
   ```

## 📊 Current Stats

| File | Lines | Purpose |
|------|-------|---------|
| commands.py | 2,855 | Core commands |
| handlers.py | 1,141 | Handler registration |
| conversations.py | 815 | Interactive flows |
| loans.py | ~700 | Loan management |
| emis.py | ~600 | EMI tracking |
| transfers_wallets.py | ~250 | Transfers & wallets |

**Total**: ~6,300+ lines of bot logic

## 🚀 Usage

All handlers are automatically registered in `handlers.py`:

```python
def register_handlers(app: Application):
    # Core commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("add", add_transaction_command))
    ...
    
    # Conversations
    app.add_handler(split_conversation)
    app.add_handler(recurring_conversation)
    
    # New features
    app.add_handler(loan_conv_handler)
    app.add_handler(loan_repay_conv_handler)
    app.add_handler(emi_conv_handler)
    
    # Commands
    app.add_handler(CommandHandler("transfer", transfer_command))
    app.add_handler(CommandHandler("addwallet", wallet_add_command))
    ...
```

## 💡 Best Practices

1. **Keep core files stable** - Don't modify commands.py unless necessary
2. **Use features/ for new functionality** - Modular and testable
3. **Follow naming conventions**:
   - `_command` for simple commands
   - `_conv_handler` for conversation handlers
   - `_start`, `_callback` for conversation steps
4. **Document your features** - Add docstrings and comments
5. **Test independently** - Each feature should work in isolation
