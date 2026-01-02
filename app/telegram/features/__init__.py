"""
Features package for modular telegram bot features

This package contains interactive conversation handlers and commands for:
- Loan management (loans.py)
- EMI tracking (emis.py)
- Account transfers and digital wallets (transfers_wallets.py)
"""

from app.telegram.features.loans import (
    loan_conv_handler,
    loan_repay_conv_handler,
    loans_command,
)
from app.telegram.features.emis import (
    emi_conv_handler,
    emis_command,
    emipay_conv_handler,
)
from app.telegram.features.transfers_wallets import (
    transfer_command,
    wallet_add_command,
    wallet_load_command,
    wallets_command,
)

__all__ = [
    # Loan management
    "loan_conv_handler",
    "loan_repay_conv_handler",
    "loans_command",
    # EMI management
    "emi_conv_handler",
    "emis_command",
    "emipay_conv_handler",
    # Transfers and wallets
    "transfer_command",
    "wallet_add_command",
    "wallet_load_command",
    "wallets_command",
]
