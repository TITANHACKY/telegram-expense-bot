"""
Test email processor
"""

import pytest
from decimal import Decimal

from app.services.email_processor import EmailProcessor


def test_detect_bank_hdfc():
    """Test HDFC bank detection"""
    email_body = "Your HDFC Bank card has been debited"
    sender = "alerts@hdfcbank.net"

    bank = EmailProcessor.detect_bank(email_body, sender)
    assert bank == "HDFC"


def test_detect_bank_icici():
    """Test ICICI bank detection"""
    email_body = "ICICI Bank account statement"
    sender = "alerts@icicibank.com"

    bank = EmailProcessor.detect_bank(email_body, sender)
    assert bank == "ICICI"


def test_parse_hdfc_transaction():
    """Test parsing HDFC transaction email"""
    email_body = """
    Dear Customer,
    Your HDFC Bank Credit Card XX1234 has been debited with Rs.499.00
    at NETFLIX.COM on 01-01-2026.
    """
    sender = "alerts@hdfcbank.net"

    result = EmailProcessor.parse_transaction(email_body, sender)

    assert result["success"] is True
    assert result["bank"] == "HDFC"
    assert result["amount"] == Decimal("499.00")
    assert result["card_last4"] == "1234"
    assert result["transaction_type"] == "debit"
    assert result["confidence"] > 50


def test_categorize_transaction_food():
    """Test auto-categorization for food"""
    category = EmailProcessor.categorize_transaction("Swiggy", Decimal("500"))
    assert category == "Food"


def test_categorize_transaction_entertainment():
    """Test auto-categorization for entertainment"""
    category = EmailProcessor.categorize_transaction("Netflix", Decimal("500"))
    assert category == "Entertainment"


def test_categorize_transaction_shopping():
    """Test auto-categorization for shopping"""
    category = EmailProcessor.categorize_transaction("Amazon India", Decimal("1500"))
    assert category == "Shopping"
