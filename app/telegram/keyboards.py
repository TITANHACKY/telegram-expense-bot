"""
Telegram bot inline keyboard layouts
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from typing import List


def get_category_keyboard(
    show_back: bool = False, back_data: str = "menu_back"
) -> InlineKeyboardMarkup:
    """
    Get category selection keyboard
    """
    keyboard = [
        [
            InlineKeyboardButton("🍔 Food", callback_data="cat_food"),
            InlineKeyboardButton("🎬 Entertainment", callback_data="cat_entertainment"),
        ],
        [
            InlineKeyboardButton("🛒 Shopping", callback_data="cat_shopping"),
            InlineKeyboardButton("📱 Utilities", callback_data="cat_utilities"),
        ],
        [
            InlineKeyboardButton("🚗 Transport", callback_data="cat_transport"),
            InlineKeyboardButton("🏥 Health", callback_data="cat_health"),
        ],
        [
            InlineKeyboardButton("🏠 Home", callback_data="cat_home"),
            InlineKeyboardButton("💼 Work", callback_data="cat_work"),
        ],
        [
            InlineKeyboardButton("📚 Education", callback_data="cat_education"),
            InlineKeyboardButton("✈️ Travel", callback_data="cat_travel"),
        ],
        [InlineKeyboardButton("📦 Other", callback_data="cat_other")],
    ]
    if show_back:
        keyboard.append([InlineKeyboardButton("🔙 Back", callback_data=back_data)])
    return InlineKeyboardMarkup(keyboard)


def get_transaction_confirmation_keyboard(transaction_id: str) -> InlineKeyboardMarkup:
    """
    Get transaction confirmation keyboard (for email notifications)
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "✅ Confirm", callback_data=f"confirm_{transaction_id}"
            ),
            InlineKeyboardButton("✏️ Edit", callback_data=f"edit_{transaction_id}"),
        ],
        [InlineKeyboardButton("❌ Reject", callback_data=f"reject_{transaction_id}")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_split_method_keyboard() -> InlineKeyboardMarkup:
    """
    Get split method selection keyboard
    """
    keyboard = [
        [InlineKeyboardButton("➗ Equal Split", callback_data="split_equal")],
        [InlineKeyboardButton("💰 Custom Amounts", callback_data="split_unequal")],
        [InlineKeyboardButton("📊 By Percentage", callback_data="split_percentage")],
        [InlineKeyboardButton("❌ Cancel", callback_data="split_cancel")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_settlement_keyboard(split_id: str) -> InlineKeyboardMarkup:
    """
    Get split settlement keyboard
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "✅ Fully Settled", callback_data=f"settle_full_{split_id}"
            )
        ],
        [
            InlineKeyboardButton(
                "💵 Partial Payment", callback_data=f"settle_partial_{split_id}"
            )
        ],
        [InlineKeyboardButton("🔔 Send Reminder", callback_data=f"remind_{split_id}")],
        [
            InlineKeyboardButton(
                "❌ Cancel Split", callback_data=f"cancel_split_{split_id}"
            )
        ],
        [InlineKeyboardButton("🔙 Back", callback_data="split_back")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_recurring_action_keyboard(recurring_id: str) -> InlineKeyboardMarkup:
    """
    Get recurring payment action keyboard
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "✏️ Edit", callback_data=f"recurring_edit_{recurring_id}"
            ),
            InlineKeyboardButton(
                "⏸️ Pause", callback_data=f"recurring_pause_{recurring_id}"
            ),
        ],
        [
            InlineKeyboardButton(
                "🗑️ Delete", callback_data=f"recurring_delete_{recurring_id}"
            )
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_settings_keyboard() -> InlineKeyboardMarkup:
    """
    Get settings menu keyboard
    """
    keyboard = [
        [
            InlineKeyboardButton("🌍 Timezone", callback_data="settings_timezone"),
            InlineKeyboardButton("💱 Currency", callback_data="settings_currency"),
        ],
        [
            InlineKeyboardButton("📧 Email Accounts", callback_data="settings_email"),
            InlineKeyboardButton("💳 Cards", callback_data="settings_cards"),
        ],
        [
            InlineKeyboardButton(
                "🔔 Notifications", callback_data="settings_notifications"
            ),
            InlineKeyboardButton("🗂️ Categories", callback_data="settings_categories"),
        ],
        [InlineKeyboardButton("📊 Export Data", callback_data="settings_export")],
        [InlineKeyboardButton("🔙 Back to Menu", callback_data="menu_main")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_yes_no_keyboard(action: str, item_id: str = "") -> InlineKeyboardMarkup:
    """
    Generic yes/no confirmation keyboard
    """
    keyboard = [
        [
            InlineKeyboardButton("✅ Yes", callback_data=f"yes_{action}_{item_id}"),
            InlineKeyboardButton("❌ No", callback_data=f"no_{action}_{item_id}"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """
    Main menu keyboard for /start command
    """
    keyboard = [
        [
            InlineKeyboardButton("💰 Add Expense", callback_data="menu_add_expense"),
            InlineKeyboardButton("💳 View Cards", callback_data="menu_cards"),
        ],
        [
            InlineKeyboardButton("📊 Statistics", callback_data="menu_stats"),
            InlineKeyboardButton("👥 Friends", callback_data="menu_friends"),
        ],
        [
            InlineKeyboardButton("🔄 Subscriptions", callback_data="menu_recurring"),
            InlineKeyboardButton("📋 Transactions", callback_data="menu_transactions"),
        ],
        [
            InlineKeyboardButton("⚙️ Settings", callback_data="menu_settings"),
            InlineKeyboardButton("❓ Help", callback_data="menu_help"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_card_action_keyboard(card_id: str) -> InlineKeyboardMarkup:
    """
    Action keyboard for individual card
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "📊 View Usage", callback_data=f"card_usage_{card_id}"
            ),
            InlineKeyboardButton("✏️ Edit", callback_data=f"card_edit_{card_id}"),
        ],
        [InlineKeyboardButton("🗑️ Delete", callback_data=f"card_delete_{card_id}")],
        [InlineKeyboardButton("🔙 Back", callback_data="menu_cards")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_friend_action_keyboard(friend_id: str) -> InlineKeyboardMarkup:
    """
    Action keyboard for individual friend
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "💸 Lend Money", callback_data=f"friend_lend_{friend_id}"
            ),
            InlineKeyboardButton(
                "📥 Borrow Money", callback_data=f"friend_borrow_{friend_id}"
            ),
        ],
        [
            InlineKeyboardButton(
                "✅ Settle", callback_data=f"friend_settle_{friend_id}"
            ),
            InlineKeyboardButton(
                "📝 History", callback_data=f"friend_history_{friend_id}"
            ),
        ],
        [InlineKeyboardButton("🗑️ Remove", callback_data=f"friend_remove_{friend_id}")],
        [InlineKeyboardButton("🔙 Back", callback_data="menu_friends")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_balance_action_keyboard(friend_id: str, balance: float) -> InlineKeyboardMarkup:
    """
    Quick action keyboard for balances
    """
    keyboard = []

    if balance > 0:  # You owe them
        keyboard.append(
            [
                InlineKeyboardButton(
                    f"✅ Settle ₹{abs(balance):.0f}",
                    callback_data=f"balance_settle_full_{friend_id}",
                ),
                InlineKeyboardButton(
                    "💰 Partial", callback_data=f"balance_settle_partial_{friend_id}"
                ),
            ]
        )
    elif balance < 0:  # They owe you
        keyboard.append(
            [
                InlineKeyboardButton(
                    "🔔 Send Reminder", callback_data=f"balance_remind_{friend_id}"
                ),
                InlineKeyboardButton(
                    "✅ Mark Settled", callback_data=f"balance_mark_settled_{friend_id}"
                ),
            ]
        )

    keyboard.append(
        [
            InlineKeyboardButton(
                "📝 View History", callback_data=f"balance_history_{friend_id}"
            ),
        ]
    )

    return InlineKeyboardMarkup(keyboard)


def get_transaction_pagination_keyboard(
    page: int, total_pages: int, days_filter: int = None
) -> InlineKeyboardMarkup:
    """
    Pagination keyboard for transactions list
    """
    keyboard = []

    # Filter buttons
    filter_row = []
    for days in [7, 30, 90]:
        label = f"{'✓ ' if days_filter == days else ''}{days}D"
        filter_row.append(
            InlineKeyboardButton(label, callback_data=f"txn_filter_{days}")
        )
    keyboard.append(filter_row)

    # Pagination buttons
    nav_row = []
    if page > 1:
        nav_row.append(
            InlineKeyboardButton("⬅️ Previous", callback_data=f"txn_page_{page-1}")
        )
    nav_row.append(
        InlineKeyboardButton(f"📄 {page}/{total_pages}", callback_data="txn_page_info")
    )
    if page < total_pages:
        nav_row.append(
            InlineKeyboardButton("➡️ Next", callback_data=f"txn_page_{page+1}")
        )

    if nav_row:
        keyboard.append(nav_row)

    return InlineKeyboardMarkup(keyboard)


def get_category_budget_keyboard(category_id: str) -> InlineKeyboardMarkup:
    """
    Budget action keyboard for category
    """
    keyboard = [
        [
            InlineKeyboardButton(
                "💰 Set Budget", callback_data=f"budget_set_{category_id}"
            ),
            InlineKeyboardButton(
                "📊 View Trends", callback_data=f"budget_trends_{category_id}"
            ),
        ],
        [
            InlineKeyboardButton(
                "🗑️ Remove Budget", callback_data=f"budget_remove_{category_id}"
            )
        ],
        [InlineKeyboardButton("🔙 Back", callback_data="budget_back")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_stats_period_keyboard() -> InlineKeyboardMarkup:
    """
    Time period selection for stats
    """
    keyboard = [
        [
            InlineKeyboardButton("📅 Today", callback_data="stats_period_1"),
            InlineKeyboardButton("📅 Week", callback_data="stats_period_7"),
            InlineKeyboardButton("📅 Month", callback_data="stats_period_30"),
        ],
        [
            InlineKeyboardButton("📅 Quarter", callback_data="stats_period_90"),
            InlineKeyboardButton("📅 Year", callback_data="stats_period_365"),
            InlineKeyboardButton("📅 Custom", callback_data="stats_period_custom"),
        ],
        [InlineKeyboardButton("🔙 Back", callback_data="menu_stats")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_friend_selection_keyboard(
    friends_list: List[tuple], action_prefix: str
) -> InlineKeyboardMarkup:
    """
    Friend selection keyboard for borrow/lend actions
    friends_list: List of (friend_id, friend_name) tuples
    """
    keyboard = []
    row = []

    for friend_id, friend_name in friends_list:
        row.append(
            InlineKeyboardButton(
                f"👤 {friend_name}", callback_data=f"{action_prefix}_{friend_id}"
            )
        )
        if len(row) >= 2:
            keyboard.append(row)
            row = []

    if row:
        keyboard.append(row)

    keyboard.append(
        [InlineKeyboardButton("❌ Cancel", callback_data=f"{action_prefix}_cancel")]
    )

    return InlineKeyboardMarkup(keyboard)


def get_recurring_management_keyboard(
    recurring_id: str, is_active: bool
) -> InlineKeyboardMarkup:
    """
    Enhanced recurring payment management keyboard
    """
    keyboard = []

    # Primary actions
    action_row = [
        InlineKeyboardButton("✏️ Edit", callback_data=f"recurring_edit_{recurring_id}"),
    ]

    if is_active:
        action_row.append(
            InlineKeyboardButton(
                "⏸️ Pause", callback_data=f"recurring_pause_{recurring_id}"
            )
        )
    else:
        action_row.append(
            InlineKeyboardButton(
                "▶️ Resume", callback_data=f"recurring_resume_{recurring_id}"
            )
        )

    keyboard.append(action_row)

    # Secondary actions
    keyboard.append(
        [
            InlineKeyboardButton(
                "💳 Change Card", callback_data=f"recurring_changecard_{recurring_id}"
            ),
            InlineKeyboardButton(
                "📝 History", callback_data=f"recurring_history_{recurring_id}"
            ),
        ]
    )

    keyboard.append(
        [
            InlineKeyboardButton(
                "🗑️ Delete", callback_data=f"recurring_delete_{recurring_id}"
            ),
        ]
    )

    return InlineKeyboardMarkup(keyboard)


def get_card_selection_keyboard(
    cards: list, recurring_id: str, include_no_card: bool = True
) -> InlineKeyboardMarkup:
    """
    Card selection keyboard for recurring payment
    cards: List of CreditCard objects
    recurring_id: ID of the recurring payment
    include_no_card: Whether to include 'No Card' option
    """
    keyboard = []

    # Add card options
    for card in cards:
        keyboard.append(
            [
                InlineKeyboardButton(
                    f"💳 {card.card_name} (••{card.last_4_digits})",
                    callback_data=f"recurring_setcard_{card.id}",
                )
            ]
        )

    # Add 'No Card' option
    if include_no_card:
        keyboard.append(
            [
                InlineKeyboardButton(
                    "💵 Other Payment Method (No Card)",
                    callback_data="recurring_setcard_none",
                )
            ]
        )

    # Add back button
    keyboard.append(
        [
            InlineKeyboardButton(
                "🔙 Back", callback_data=f"recurring_back_{recurring_id}"
            )
        ]
    )

    return InlineKeyboardMarkup(keyboard)


def get_date_selection_keyboard() -> InlineKeyboardMarkup:
    """
    Get date selection keyboard (Today or Past Date)
    """
    keyboard = [
        [
            InlineKeyboardButton("📅 Today", callback_data="date_today"),
            InlineKeyboardButton("📆 Past Date", callback_data="date_past"),
        ],
        [InlineKeyboardButton("❌ Cancel", callback_data="date_cancel")],
    ]
    return InlineKeyboardMarkup(keyboard)


def get_calendar_keyboard(year: int, month: int) -> InlineKeyboardMarkup:
    """
    Generate a calendar keyboard for the given year and month
    """
    import calendar
    from datetime import datetime

    # Month names
    month_names = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]

    keyboard = []

    # Header row with month and year
    keyboard.append(
        [
            InlineKeyboardButton(
                f"📅 {month_names[month - 1]} {year}", callback_data="cal_ignore"
            )
        ]
    )

    # Navigation row
    keyboard.append(
        [
            InlineKeyboardButton("◀️", callback_data=f"cal_prev_{year}_{month}"),
            InlineKeyboardButton("Today", callback_data="cal_today"),
            InlineKeyboardButton("▶️", callback_data=f"cal_next_{year}_{month}"),
        ]
    )

    # Weekday headers
    keyboard.append(
        [
            InlineKeyboardButton(day, callback_data="cal_ignore")
            for day in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
        ]
    )

    # Calendar days
    month_calendar = calendar.monthcalendar(year, month)
    today = datetime.now()

    for week in month_calendar:
        row = []
        for day in week:
            if day == 0:
                # Empty cell
                row.append(InlineKeyboardButton(" ", callback_data="cal_ignore"))
            else:
                # Check if this is today
                is_today = (
                    day == today.day and month == today.month and year == today.year
                )
                # Check if date is in the future
                date_obj = datetime(year, month, day)
                is_future = date_obj > today

                if is_future:
                    # Future dates are disabled
                    row.append(InlineKeyboardButton(" ", callback_data="cal_ignore"))
                elif is_today:
                    # Highlight today
                    row.append(
                        InlineKeyboardButton(
                            f"•{day}•", callback_data=f"cal_day_{year}_{month}_{day}"
                        )
                    )
                else:
                    # Selectable past date
                    row.append(
                        InlineKeyboardButton(
                            str(day), callback_data=f"cal_day_{year}_{month}_{day}"
                        )
                    )
        keyboard.append(row)

    # Cancel button
    keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="cal_cancel")])

    return InlineKeyboardMarkup(keyboard)
